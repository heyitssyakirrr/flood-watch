# Klang Valley Flash-Flood Watch

Warns Klang Valley residents **30–60 minutes before a river station reaches Warning level**, using live JPS rain and river readings, a trained model, and an LLM that writes the alert in Malay and English.

> **Prototype, not an official warning service.** Always follow JPS, MetMalaysia and NADMA.
> Data: Jabatan Pengairan dan Saliran (JPS) Malaysia, Public InfoBanjir.

Status: Phase 0 (setup). See [`docs/progress.md`](docs/progress.md).

## Quick start

```bash
uv sync
uv run pytest
```
