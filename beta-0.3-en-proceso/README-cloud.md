# Railway pilot — Puno en Movimiento

Independent deployment copy. Do not connect the GitHub repository.

Dockerfile at the root. Mount a persistent volume at `/data` before deployment.
Set `PUNO_API_KEY`, `PUNO_SECRETO` (random, at least 32 characters each) and
`PUNO_ADMIN_CLAVE_HASH` (PBKDF2 hash); set `PUNO_ADMIN_USUARIO` as needed.
Generate a public HTTPS domain and configure health check `/api/v1/salud`.

The initial graph contains only public OpenStreetMap road edges and nodes. The
application initializes a new SQLite database without participant data.
