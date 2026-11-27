# PROPO · web publicada y robot de datos

Este repositorio publica **https://propo.es** y mantiene al día los datos abiertos de contratación pública que usa la web
(Plataforma de Contratación del Sector Público, plataformas autonómicas, TED y BORME).

- `web/` — la aplicación ya compilada y **cifrada** (la deja aquí automáticamente el repositorio privado de la aplicación).
- `scripts/` — robots que leen las fuentes oficiales de datos abiertos.
- `.github/workflows/update.yml` — cada 10 minutos actualiza los datos y vuelve a publicar la web.
- `.github/workflows/knowledge.yml` — base de conocimiento de informes de valoración (rama `conocimiento`).

© PROPO. Todos los derechos reservados. El código de la aplicación no es público.
