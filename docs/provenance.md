# Packaging and publication notes

- Studio source, frontend, Dockerfile and dependency lists are from the final Yandex backup. The OpenStack backup contains an earlier backend; it is not substituted for the final Studio source.
- Both clouds' benchmark records and selected deployment evidence are preserved. The combined CSV is the original Yandex backup comparison. Older recovery notes in that backup described reconstructed benchmark/service code; this repository should not be represented as a complete original server image or full development history.
- Packaging changes: environment argument for the baseline, isolated benchmark run directories, comparison script without hard-coded historical input, Compose file, ignore rules and English documentation. These changes do not alter the historical measurements or Studio code.
- The academic report and generated application-centered presentation are included in their available original editable formats. The presentation may predate the final manual slide deletions made for the defense. The colleague's reference presentation is excluded.
- Only selected application screenshots are included; cloud-console/browser-toolbar screenshots and raw service logs are omitted to minimize exposure of account and infrastructure details. Academic files may still contain screenshots or personal/institutional details. Review them before public release; remove or replace them if needed.
- No license is chosen on the owner's behalf. Check university policy and third-party rights before publishing. The repository has not been pushed to GitHub.
- Packaging validation is static; no new model training or Docker build is performed here. Historical cloud evidence is included separately.
