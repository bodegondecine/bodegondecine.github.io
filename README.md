# 🍷 Bodegón de Cine

¿No sabés qué ver? La casa te sugiere películas y te dice dónde verlas **en Argentina**.

App: https://bodegondecine.github.io

## Qué hay en esta carpeta

| Archivo | Para qué sirve |
|---|---|
| `index.html` | La página (diseño y funciones). |
| `data/movies.json` | La carta de películas. **No se toca a mano**: la arma el programa. |
| `scripts/actualizar_carta.py` | El programa que baja las películas y plataformas de TMDB. |
| `.github/workflows/actualizar-carta.yml` | Corre el programa todos los lunes y publica la página. |
| `manifest.webmanifest`, `sw.js`, `icons/` | Lo que hace falta para instalarla como app en el celular. |

## Cómo se actualiza

Todos los lunes a la mañana GitHub corre el programa solo. Para correrlo a mano:
**Actions → Actualizar la carta → Run workflow**.

La clave de TMDB está guardada como secreto `TMDB_TOKEN`
(Settings → Secrets and variables → Actions). Nunca se pega en el código.

## Ajustes (opcional)

En el archivo del workflow se pueden agregar, debajo de `TMDB_TOKEN`:

- `MIN_VOTES: "250"`: votos mínimos para que entre una película (menos = más películas).
- `MIN_VOTES_LOCAL: "25"`: lo mismo, para Argentina, Latinoamérica y España.
- `MAX_MOVIES: "12000"`: tope total.

## Reglas de la casa

- Solo el catálogo de **Argentina**. Sin Movistar TV, MUBI ni MGM+.
- El género manda; si se marcan varios, tienen que ser todos a la vez.
- Títulos como se conocen en Argentina/Latinoamérica.

---
Datos y afiches: [TMDB](https://www.themoviedb.org/). Plataformas: [JustWatch](https://www.justwatch.com/ar).
Este producto usa la API de TMDB pero no está avalado ni certificado por TMDB.
