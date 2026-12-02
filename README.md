# Qdrant metadata filter study

A synthetic Python example of exact metadata filtering with the Qdrant client in memory. Three two-dimensional points are ranked by cosine similarity and filtered by the `team` payload. Queries return IDs in Qdrant's score order.

| Team | Expected IDs |
| --- | --- |
| red | `[1, 3]` |
| blue | `[2]` |
| green | `[]` |

The example validates the batch before creating the collection and rejects unknown teams and malformed vectors before querying. The metadata filter is an application query contract. Authorization and tenant isolation require their own controls.

## Reference dependency

The study targets [qdrant-client 1.17.0 at the recorded source commit](https://github.com/qdrant/qdrant-client/commit/e7101dc5baf4d3ce7d6321e1500311619aa95a99). The dependency uses the [Apache License 2.0](https://github.com/qdrant/qdrant-client/blob/e7101dc5baf4d3ce7d6321e1500311619aa95a99/LICENSE). This repository contains the consumer study and test harness. The Qdrant client package is installed separately.

## Run the offline tests

Use Linux with Python 3.10 or later and libseccomp 2. Before testing, install the client from a verified checkout of the recorded commit into an isolated Python environment. Keep that checkout at a path ending in `upstream/qdrant-client`. The suite checks the installed release and the local installation-origin suffix. Verify the source commit separately. Install the base client without FastEmbed.

From this study directory, with that environment active, run:

```sh
python -B offline_check.py --preflight
python -B offline_check.py
```

The runner configures a disposable environment and uses the process-local network denial helper from the OSI-60 study before importing the client. The tests exercise the three team outcomes, invalid input, repeated ordering, cleanup, and detection of a missing filter. They use synthetic fixtures and an in-memory client.
