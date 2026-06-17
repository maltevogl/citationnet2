"""Generate network data from a local DuckDB snapshot (oasnap-reader)."""

import json
import re
from pathlib import Path

import pandas as pd
import requests
from oasnap_reader.lookup import LookupDB
from tqdm.autonotebook import tqdm


class LocalGetRecords:
    """Build citation networks from a local DuckDB built by oasnap-reader.

    Accepts the same arguments and returns the same output format as
    :class:`~citationnet.network.GetRecords`, but uses a local DuckDB
    snapshot instead of the OpenAlex REST API.  Only a single API call
    is made when the input identifier must be resolved (e.g. a raw DOI
    that is not already an OpenAlex work ID).
    """

    def __init__(self, db_path: Path, outpath: Path, citeLimitNodes: int = 1) -> None:
        self.db = LookupDB(db_path=db_path)
        self.outpath = outpath
        self.citeLimitNodes = citeLimitNodes
        self.nodes: list[dict] = []
        self.edges: list[dict] = []
        self.seed_year: int = 0
        self.seed_oa_id: str = ""
        self._seed_references: list[str] = []
        self._l1_citation_ids: list[str] = []
        self._l1_reference_ids: list[str] = []

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _resolve_id(self, identifier: str) -> str:
        """Return a bare OpenAlex work ID (e.g. 'W123456789').

        Handles:
        - OpenAlex IDs with or without the 'https://openalex.org/' prefix
        - DOIs with or without 'doi:' prefix (resolved via one API call)
        """
        stripped = identifier.strip()
        # Strip full URL prefix
        if stripped.startswith("https://openalex.org/"):
            stripped = stripped.split("/")[-1]
        # Bare OA ID: W followed by digits
        if re.fullmatch(r"W\d+", stripped):
            return stripped
        # DOI with explicit prefix
        if stripped.startswith("doi:"):
            stripped = stripped[4:]
        resp = requests.get(f"https://api.openalex.org/works/{stripped}", timeout=10)
        if resp.status_code != 200:
            msg = f"Could not resolve '{identifier}': HTTP {resp.status_code}"
            raise ValueError(msg)
        return resp.json()["id"].split("/")[-1]

    def _cleanNode(self, row: pd.Series) -> dict:
        pub_year = int(row["publication_year"]) if pd.notna(row["publication_year"]) else self.seed_year
        raw_field = row.get("primary_field", "")
        topic = str(raw_field) if raw_field else "None"
        return {
            "id": str(row["oa_id"]),
            "publication_year": pub_year,
            "cited_by_count": int(row["cited_by_count"]) if pd.notna(row.get("cited_by_count")) else 0,
            "fz": 5 * (pub_year - self.seed_year),
            "topic": topic,
        }

    def _checkData(self) -> tuple[list, list]:
        """Remove low-citation nodes and any edges pointing to missing nodes."""
        node_ids = [x["id"] for x in self.nodes if x["cited_by_count"] > self.citeLimitNodes]
        nodes = [x for x in self.nodes if x["id"] in node_ids]
        node_id_set = set(node_ids)
        source_ids = {x["source"] for x in self.edges}
        target_ids = {x["target"] for x in self.edges}
        missing_source = source_ids - node_id_set
        missing_target = target_ids - node_id_set
        if missing_source or missing_target:
            edges = [
                x for x in self.edges
                if x["source"] not in missing_source and x["target"] not in missing_target
            ]
        else:
            edges = self.edges
        return nodes, edges

    # ------------------------------------------------------------------
    # Public query methods (mirror GetRecords interface)
    # ------------------------------------------------------------------

    def getStart(self, doi: str, citationlimit: int) -> tuple[str, int]:
        """Look up the seed publication in the local DB."""
        oa_id = self._resolve_id(doi)
        df = self.db.get_by_ids([oa_id])
        if df.empty:
            msg = (
                f"Work '{oa_id}' not found in the local database. "
                "Make sure the snapshot was built with oasnap-reader >= 0.2.0."
            )
            raise ValueError(msg)
        row = df.iloc[0]
        self.seed_oa_id = oa_id
        self.seed_year = int(row["publication_year"])
        cited_by_count = int(row["cited_by_count"]) if pd.notna(row.get("cited_by_count")) else 0
        if cited_by_count > citationlimit:
            return ("Abort", cited_by_count)
        seed_node = self._cleanNode(row)
        seed_node["isSource"] = True
        self.nodes.append(seed_node)
        refs = row.get("references")
        self._seed_references = list(refs) if refs is not None else []
        return ("Continue", cited_by_count)

    def getCitations(self, worksid: str, level: str = "citation_1") -> str:
        """Find all works in the DB whose references list contains worksid."""
        oa_id = worksid.split("/")[-1]
        df = self.db._conn.execute(
            "SELECT * FROM works WHERE list_has_any(references, ?)",
            [[oa_id]],
        ).df()
        for _, row in df.iterrows():
            self.edges.append({
                "source": str(row["oa_id"]),
                "target": oa_id,
                "year": int(row["publication_year"]) if pd.notna(row["publication_year"]) else self.seed_year,
                "level": level,
            })
            self.nodes.append(self._cleanNode(row))
        if level == "citation_1":
            self._l1_citation_ids = list(df["oa_id"]) if not df.empty else []
        return level

    def getReferences(self, worksid: str, level: str = "reference_1") -> str:
        """Fetch references of a work from the local DB."""
        oa_id = worksid.split("/")[-1]
        if level == "reference_1":
            ref_ids = self._seed_references
        else:
            ref_df = self.db.get_by_ids([oa_id])
            if ref_df.empty:
                return level
            refs = ref_df.iloc[0].get("references")
            ref_ids = list(refs) if refs is not None else []

        if not ref_ids:
            return level

        results = self.db.get_by_ids(ref_ids)
        for _, row in results.iterrows():
            self.edges.append({
                "source": oa_id,
                "target": str(row["oa_id"]),
                "year": int(row["publication_year"]) if pd.notna(row["publication_year"]) else self.seed_year,
                "level": level,
            })
            self.nodes.append(self._cleanNode(row))

        if level == "reference_1":
            self._l1_reference_ids = list(results["oa_id"]) if not results.empty else []
        return level

    def _getCitationsBatch(self, target_ids: list[str], level: str) -> None:
        """Single-scan citation lookup for all target_ids at once.

        Used for L2 citations to avoid one full-table scan per L1 citation paper.
        """
        if not target_ids:
            return
        target_set = set(target_ids)
        df = self.db._conn.execute(
            "SELECT * FROM works WHERE list_has_any(references, ?)",
            [target_ids],
        ).df()
        for _, row in df.iterrows():
            row_refs = set(row.get("references") or [])
            for target_id in row_refs & target_set:
                self.edges.append({
                    "source": str(row["oa_id"]),
                    "target": target_id,
                    "year": int(row["publication_year"]) if pd.notna(row["publication_year"]) else self.seed_year,
                    "level": level,
                })
            self.nodes.append(self._cleanNode(row))

    def getNetwork(self, doi: str, citationlimit: int) -> Path | tuple:
        """Build the full citation/reference network and save it as JSON."""
        return_value = self.getStart(doi, citationlimit)
        if return_value[0] == "Abort":
            return return_value

        self.getCitations(self.seed_oa_id)
        self.getReferences(self.seed_oa_id)

        for elem in tqdm(self._l1_reference_ids, leave=False):
            self.getReferences(elem, level="references_2")

        self._getCitationsBatch(self._l1_citation_ids, level="citation_2")

        clean_nodes, clean_edges = self._checkData()
        dedup_nodes = [dict(t) for t in {tuple(d.items()) for d in clean_nodes}]
        outformat = {"nodes": dedup_nodes, "links": clean_edges}

        outfile = Path(self.outpath, f"{self.seed_oa_id}.json")
        with outfile.open("w", encoding="utf8") as ofile:
            json.dump(outformat, ofile, ensure_ascii=True)
        return outfile
