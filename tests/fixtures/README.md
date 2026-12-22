# Test fixtures

Copies of real SmiteBrain API responses, recorded by the project's owners, so that the tests
need no network and no other repository.

| Files | Origin |
|---|---|
| `*.json` without a marker | Recorded response, unchanged |
| `*.trimmed.json` | Recorded response with rows dropped from its long lists. `meta.count` and `meta.names` still describe the full response |
| `home.*.json`, `api-catalog.json` | Recorded response, taken from the Rust crate's fixtures |
| `*.synthetic.*` | Written by hand: a receipt as the API documents it, and a one-colour PNG in place of game art |

`forward.*.synthetic.json` hold what the API might send later: unknown fields, unknown enum
values and nulls. They come from the Rust crate's tests.

Bodies written by hand inside a test are labelled there.

The data's stats are licensed CC BY 4.0: Stats by smitebrain, https://smitebrain.com. Game
names and text belong to Hi-Rez Studios.
