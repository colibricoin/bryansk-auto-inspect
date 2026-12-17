# Architecture

- Keep home-server deployment isolated under `deploy/home-server`; prepare a separate installation copy so Cloud preview and production remain unchanged.
- Preserve the Vite frontend and existing Edge Functions for self-hosting; use the pinned upstream container stack instead of adding another application server.
- Keep the database at home and expose the website through a loopback-only reverse SSH tunnel to the VPS; this avoids public database and dashboard ports.