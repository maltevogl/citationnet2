# CitationNet

![NPM Version](https://img.shields.io/npm/v/citationnet.svg) ![PyPI](https://img.shields.io/pypi/v/citationnet?label=pypi%20package) [![DH community code review: June 2024](https://img.shields.io/badge/DHCodeReview-July_2024-blue)](https://github.com/DHCodeReview/citationnet/pull/1) [![Documentation Status](https://readthedocs.org/projects/citationnet/badge/?version=latest)](https://citationnet.readthedocs.io/en/latest/?badge=latest)


A FastAPI app to generate and display reference and citation traces of a single publication
using [OpenAlex](https://openalex.org/) metadata.

Network generation supports two backends:

- **OpenAlex API** (default) — no setup required, fetches data on demand over the internet.
- **Local DuckDB** (fast mode) — uses a local snapshot built with [oasnap-reader](https://pypi.org/project/oasnap-reader/) for near-instant network generation without any API calls.

Documentation is available on [ReadTheDocs](https://citationnet.readthedocs.io/). The javascript part of the package is available at [NPM](https://www.npmjs.com/package/citationnet).

# Installation

The recommended way to install CitationNet is with [uv](https://docs.astral.sh/uv/):

``` bash
uv sync
```

Alternatively, install with pip into a virtual environment:

``` bash
python3 -m venv env
source env/bin/activate
pip install citationnet
```

# Run the app locally

With uv:
```bash
uv run uvicorn citationnet.interface:app
```

With an activated virtual environment:
```bash
uvicorn citationnet.interface:app
```

Now open [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser and start exploring.

To close the app, press `CTRL C` in the terminal.

# Local database (fast mode)

For large-scale or repeated queries, CitationNet can use a local copy of the OpenAlex snapshot
built by [oasnap-reader](https://pypi.org/project/oasnap-reader/) (≥ 0.2.0).
This removes all API rate limits and reduces network generation from minutes to seconds.

**Requirements:** A DuckDB file produced by `oasnap-reader`. See the
[oasnap-reader documentation](https://pypi.org/project/oasnap-reader/) for instructions on
building the snapshot.

**Configuration:** Navigate to the _Settings_ page in the app (link in the navigation bar),
enter the full path to your `index.duckdb` file, and press _Save_. The app validates the path
and activates the local backend immediately. A status badge on the start page shows which
backend is currently active.

To switch back to the OpenAlex API, open _Settings_ and press _Clear_.

# Using the interface

The button _Usage_ toggles an explanation of the visual representation of the citation network.

## First query

To run a query, enter a DOI or OpenAlex ID and press the submit button. Prepend a DOI with `doi:` (e.g. `doi:10.1234/example`); bare OpenAlex IDs (e.g. `W4391580689`) are recognised automatically.

For very highly cited papers, the query time is too long. By default there is therefore a limit on the number of citations for the source publication and all other citations (200 citations). The default value can be changed.

The end of data generation is signalled by a success message stating the filename.

## Repeated querying

Query results are saved as JSON files in the data folder of the installed FastAPI package and can be accessed using the dropdown input field. When using the **OpenAlex API** backend, the filename is generated from the name of the first author and the OpenAlex ID (e.g. `Renn_W4234174590.json`). When using the **local DuckDB** backend, the filename is the OpenAlex ID alone (e.g. `W4234174590.json`).

# Visual representation

The initial graph is viewed from the side. Time ranges from bottom to top, such that newer publications are above the center and older ones below. If viewed from above, nodes farther away from the center have more citations.

Hover over a node to show DOI, year of publishing, fields of research and the number of citations according to OpenAlex. Click a node to open an info box that shows the publication using its DOI.

Click and drag inside the window to rotate the graph. Right-click and drag inside the window to move. Scroll inside the window to zoom in or out.

The menu button right next to the sidebar opens and closes the sidebar, which allows controlling the perspective (side or top), node and edge options as well as some basic layout options (cylinder radius, citation value of outer radius, and spacing around input node).

# Testing

With uv:

~~~bash
uv run pytest
~~~

With pip and an activated virtual environment, install the dev dependencies first:

~~~bash
pip install citationnet[dev]
pytest
~~~

## Building documentation

The documentation is built using _sphinx_. With uv:

~~~bash
uv run sphinx-build -d /tmp/doctree docs /tmp/docs_out --color -b html
~~~

With pip:

~~~bash
pip install citationnet[dev]
tox -e docs
~~~

# Javascript: Citationnet JS

The javascript part of the software is published as an independent package on npmjs.com.

Generates a 3D graph of publications linked by citations and references. This package is part of the citationnet software. 

The package is based on the [3D Force Graph](https://github.com/vasturiano/3d-force-graph) package and defines node parameters such that a cylinder geometry emerges. 
The z-Axis corresponds to the publication year, such that older publications are arranged towards the bottom. On each year circle, a radial force distributes publications
of the given year such, that towards the inner axis, less cited papers are grouped. All publications with citations larger then a fixed limit are arranged on the outer 
circle. 

Interaction with the graph can occur via mouse, via an un-foldable menu or with keyboard shortcuts (Arrow-Up / down to select different camera perspectives).
While hovering over nodes, some basic data for the publication is shown. Clicking on a node opens an info box with a link to the source data at OpenAlex.org.

The package is used in an interface, that allows queries to OpenAlex for generating new datasets. The input JSON dataset needs to have the form of a list of nodes and links:
```YAML
{ 
"nodes": [
    "id": string,
    "publication_year": number,
    "cited_by_count": number,
    "topic": string,
    "fz": number
    ], 
"links": [
    "source": string,
    "target": string,
    "year": number,
    "level": string
    ]
}
```
where nodes are dictionaries containing an `id`, `publication year`, `cited by count`, `fz` and `topic` key. Additionally, the source publication used for generating the dataset contains the key `isSource`. For each publication a z-coordinate value `fz` is precalculated during dataset generation, corresponding to the scaled distance in years to the source publication, e.g. `5*(1995 - 2020)` for a publication in 2020 which references a paper from 1995.

The links contain information about `source` and `target` nodes, the `year` of the link and a `level` information. See network code of the interface part for details [MPIGEA / Interface](https://gitlab.gwdg.de/mpigea/dt/citationnet) 

## Development

The package is written in Typescript and includes some CSS definitions for the info box and options menu design. The configurations can be found at the source code repo at the [MPIGEA / Javascript](https://gitlab.gwdg.de/mpigea/dt/citationnet).

To build a new version locally run 
```bash
npm run build
```
to build a new version. 

To run the implemented tests run
```bash
npm run test
``` 

To calculate the hash of a new version to be used in the Content Security Policy header use the following one-liner for each file (js/css)
```bash
cat citationnet.(css|js) | openssl dgst -sha384 -binary | openssl base64 -A
```

# Known limitations

# Roadmap

Kindly reach out to us, if this package could be valuable for your work. 

# Funding information

The development was originally part of the research project [ModelSEN](https://modelsen.gea.mpg.de)

> Socio-epistemic networks: Modelling Historical Knowledge Processes,

in Department I of the Max Planck Institute for the History of Science, Berlin, Germany
and funded by the Federal Ministry of Education and Research, Germany (Grant No. 01 UG2131).

The current iteration was created as part of outreach initiatives of the Max Planck Institute for Geoanthropology, Jena, Germany
