CitationNet visualization
=========================

This FastAPI app generates tree structures for citation (and their citations)
and references (and their references) of a
source publication using data from `OpenAlex <https://openalex.org>`_ and
displays this tree as a 3D network.

Network generation supports two backends: the **OpenAlex API** (default, no setup
required) and a **local DuckDB snapshot** built with
`oasnap-reader <https://pypi.org/project/oasnap-reader/>`_ for near-instant,
offline network generation. The active backend is configured via the *Settings*
page in the web interface.

The development was part of the research project `ModelSEN <https://modelsen.gea.mpg.de>`_
Socio-epistemic networks: Modelling Historical Knowledge Processes,
part of Department I of the Max Planck Institute for the History of Science and
funded by the Federal Ministry of Education and Research, Germany (Grant No. 01 UG2131).

The work is continued at the department for Structural Changes of the Technosphere, 
Max Planck Institute of Geoanthropology, Jena.

.. image:: _static/bmbf.png

.. toctree::
   :maxdepth: 3
   :caption: Contents:

   readme
   authors
   license




Indices and tables
==================

* :ref:`genindex`
* :ref:`modindex`
* :ref:`search`
