# Task 006.1 — Embedding Dependency and License Inventory

**Review status:** preliminary engineering inventory, not legal advice or a
distribution clearance. The pinned model was downloaded only for authorized
internal evaluation. Its isolated runtime dependencies are locked separately
in `apps/embedding-worker/uv.lock`; the API lock remains independent.

## Current backend lock

The backend uses `apps/api/uv.lock`. The table records versions resolved in
that lock and license expressions reported by locally installed distribution
metadata. `colorama` and `pwdlib` metadata did not provide a normalized license
expression in this inspection; `shanaya-api` is the internal project. These
entries require review against the exact wheel/source archives before external
redistribution. License metadata is not a substitute for a full SBOM or
third-party notice bundle.

| Package | Locked version | Reported license / status |
| --- | --- | --- |
| aiosmtplib | 5.1.3 | MIT |
| alembic | 1.20.1 | MIT |
| annotated-doc | 0.0.6 | MIT |
| annotated-types | 0.8.0 | MIT |
| anyio | 4.16.0 | MIT |
| argon2-cffi | 25.1.0 | MIT |
| argon2-cffi-bindings | 26.1.0 | MIT |
| asyncpg | 0.32.0 | Apache-2.0 |
| certifi | 2026.10.23 | MPL-2.0 |
| cffi | 2.1.1 | MIT-0 |
| click | 8.5.1 | BSD-3-Clause |
| colorama | 0.4.6 | Not declared in installed metadata; verify exact distribution |
| cryptography | 49.0.0 | Apache-2.0 OR BSD-3-Clause |
| dnspython | 2.9.2 | ISC |
| email-validator | 2.3.0 | Unlicense |
| fastapi | 0.162.5 | MIT |
| greenlet | 3.5.6 | MIT AND PSF-2.0 |
| h11 | 0.16.0 | MIT |
| httpcore | 1.0.9 | BSD-3-Clause |
| httpx | 0.28.1 | BSD-3-Clause |
| idna | 3.20 | BSD-3-Clause |
| iniconfig | 2.3.1 | MIT |
| mako | 1.4.3 | MIT |
| markupsafe | 3.0.4 | BSD-3-Clause |
| opentelemetry-api | 1.45.2 | Apache-2.0 |
| packaging | 26.3 | Apache-2.0 OR BSD-2-Clause |
| pgvector | 0.5.1 | MIT |
| pluggy | 1.7.0 | MIT |
| pwdlib | 0.3.1 | Not declared in installed metadata; verify exact distribution |
| pycparser | 3.12 | BSD-3-Clause |
| pydantic | 2.14.3 | MIT |
| pydantic-core | 2.50.4 | MIT |
| pydantic-settings | 2.16.2 | MIT |
| pygments | 2.21.0 | BSD-2-Clause |
| pytest | 9.2.0 | MIT |
| pytest-asyncio | 1.4.1.post1 | Apache-2.0 |
| python-dotenv | 1.2.4 | BSD-3-Clause |
| redis | 8.1.0 | MIT |
| shanaya-api | 0.1.0 | Internal project; no package license declaration |
| sqlalchemy | 2.0.57 | MIT |
| starlette | 1.10.0 | BSD-3-Clause |
| typing-extensions | 4.16.0 | PSF-2.0 |
| typing-inspection | 0.4.5 | MIT |
| uvicorn | 0.54.0 | BSD-3-Clause |

## Candidate separate worker stack (not installed or locked)

| Candidate package | Upstream project license evidence | Qualification note |
| --- | --- | --- |
| sentence-transformers | Apache-2.0 in the [upstream license](https://github.com/huggingface/sentence-transformers/blob/main/LICENSE) and [project metadata](https://github.com/huggingface/sentence-transformers/blob/main/pyproject.toml) | Pin exact release and transitives after model approval |
| transformers | Apache-2.0 in the [upstream license](https://github.com/huggingface/transformers/blob/main/LICENSE) | Verify optional/backend dependencies for the chosen device |
| tokenizers | Apache-2.0 in the [upstream license](https://github.com/huggingface/tokenizers/blob/main/LICENSE) | Exact version is part of the embedding identity |
| huggingface-hub | Apache-2.0 in the [upstream project](https://github.com/huggingface/huggingface_hub) | Needed only for controlled artifact retrieval; offline serving may not need it |
| safetensors | Apache-2.0 in the [upstream license](https://github.com/huggingface/safetensors/blob/main/LICENSE) | Model format library; model weights have a separate rights record |
| torch | PyTorch core is BSD-3-Clause, while wheel distributions include multiple separately licensed third-party components; see [PyTorch license metadata](https://github.com/pytorch/pytorch/blob/main/pyproject.toml) and [license file](https://github.com/pytorch/pytorch/blob/main/LICENSE) | Inspect exact macOS wheel notices; do not summarize the wheel as one license |

The candidate packages' upstream licenses do not clear the model artifact or
their full dependency closure. Resolve pinned package versions, generate a
wheel-level SBOM/license report, retain notices, and review the model/source
rights separately before installation or distribution. Python and macOS system
libraries, Docker images, PostgreSQL/pgvector, and Node dependencies are outside
this Python-only inventory.
