# Third-Party Licenses

This project bundles third-party code under several licenses. Each dependency's license and copyright holder are listed below, grouped by stack. Licenses were verified by reading the `LICENSE` files installed in `backend/.venv/` and `frontend/node_modules/`.

---

## Backend (Python)

### MIT License

| Package                    | Version   | Copyright Holder                  |
| -------------------------- | --------- | --------------------------------- |
| `faster-whisper`           | 1.2.1     | © 2023 SYSTRAN                   |
| `fastapi`                  | 0.139.0   | © 2018 Sebastián Ramírez         |
| `pydantic-core`            | 2.46.4    | © 2022 Samuel Colvin             |

### BSD 3-Clause License

| Package                    | Version   | Copyright Holder                  |
| -------------------------- | --------- | --------------------------------- |
| `numpy`                    | (latest)  | © 2005-2023 NumPy Developers      |
| `uvicorn`                  | 0.51.0    | © 2017-present Encode OSS Ltd     |
| `httpx`                    | 0.28.1    | © 2019 Encode OSS Ltd             |

---

## Frontend (npm)

### MIT License

| Package                    | Version   | Copyright Holder                          |
| -------------------------- | --------- | ----------------------------------------- |
| `react`                    | 19.2.6    | © Meta Platforms, Inc. and affiliates      |
| `react-dom`                | 19.2.6    | © Meta Platforms, Inc. and affiliates      |
| `@tanstack/react-router`   | 1.170.7   | © 2021-present Tanner Linsley              |
| `@tanstack/react-query`    | 5.100.14  | © 2021-present Tanner Linsley              |
| `@tanstack/store`          | 0.9.3     | © 2021 Tanner Linsley                     |
| `zustand`                  | 5.0.13    | © 2019 Paul Henschel                      |
| `radix-ui`                 | 1.4.3     | © 2022 WorkOS                             |
| `clsx`                     | 2.1.1     | © Luke Edwards                            |
| `tailwind-merge`           | 3.6.0     | © 2021 Dany Castillo                      |
| `tailwindcss`              | 4.3.0     | © Tailwind Labs, Inc.                     |
| `vite`                     | 8.0.14    | © 2021-present Nuxt Contrib               |

### Apache License 2.0

| Package                    | Version   | Copyright Holder          |
| -------------------------- | --------- | ------------------------- |
| `class-variance-authority` | 0.7.1     | © Joe Bell                |

### ISC License

| Package                    | Version   | Copyright Holder                          |
| -------------------------- | --------- | ----------------------------------------- |
| `lucide-react`             | 1.16.0    | © 2026 Lucide Icons and Contributors      |

> Some Lucide icons are derived from the Feather project (© 2013-present Cole Bemis), licensed under MIT.

---

## Model server (Rust)

### MIT or Apache License 2.0

| Crate                 | Version | Copyright Holder |
| --------------------- | ------- | ---------------- |
| `candle-core`         | 0.11.1  | © Hugging Face   |
| `candle-nn`           | 0.11.1  | © Hugging Face   |
| `candle-transformers` | 0.11.1  | © Hugging Face   |

The full dependency list is `server-duplex/Cargo.lock`.

---

## Model Weights (downloaded, not bundled)

This project does **not** redistribute model weights. Models are downloaded from upstream sources by `server-duplex/scripts/setup.sh` and at first use. The license for the weights is whatever the upstream model card states — verify before redistributing any packaged bundle.

| Model                                | Source                                    | How it's loaded               |
| ------------------------------------ | ----------------------------------------- | ----------------------------- |
| PersonaPlex 7B (q4_k)                | Repos pinned in `server-duplex/scripts/setup.sh` | Downloaded by `setup.sh` |
| Mimi audio codec (CC BY 4.0)         | [HuggingFace](https://huggingface.co/kyutai/mimi) | Downloaded by `setup.sh` |
| faster-whisper `small.en`            | [HuggingFace](https://huggingface.co/Systran/faster-whisper-small.en) | Downloaded on first call |

---

## Compatibility Notes

- **MIT** (project license) is compatible with all bundled licenses above.
- **Apache-2.0** deps (class-variance-authority) carry their own patent grant — compatible with MIT applications.
- **BSD-3-Clause** deps (numpy, uvicorn, httpx) — compatible with MIT.
- **ISC** dep (lucide-react) — functionally equivalent to MIT, compatible.