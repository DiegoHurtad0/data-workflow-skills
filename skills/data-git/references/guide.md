# Cambios y revisión en Git · guía práctica

## Inspección local de solo lectura

```bash
git status --short --branch
git branch --show-current
git worktree list --porcelain
git diff --stat
git diff --cached --stat
git diff --cached --check
git ls-files --unmerged
```

Con una base ya verificada, `git diff "$BASE"...HEAD` resume los cambios desde el ancestro común. Revisar también lo que avanzó en la base. Este diff no incluye archivos sin commit. Mantener local la salida con rutas privadas.

### Casos que requieren cautela

- La rama local se llama `fix/window` y el destino efectivo es `refs/heads/main`. Bloquear el envío y conservar la rama. Una rama protegida puede ser base de revisión.
- Hay un archivo preparado por otra persona. Conservar su índice. Un worktree aislado solo sirve si se reconstruye allí el cambio con la revisión correcta.
- El notebook tiene cambios en salidas y en código. Inspeccionar ambos según la política del proyecto. No limpiar indiscriminadamente todos los notebooks.
- El remoto avanza durante las pruebas. Volver a comparar, integrar en una rama autorizada si procede y repetir los controles afectados. Un rechazo preserva trabajo concurrente.

Si ya se publicó una regresión, preparar una reversión revisable en otra rama, documentar efectos sobre datos y comprobar si se necesita una reparación separada. Revertir código no revierte una tabla escrita.

## Fuentes y aplicación

- [Git worktree](https://git-scm.com/docs/git-worktree) permite aislar líneas de trabajo concurrentes.
- [Git push](https://git-scm.com/docs/git-push) documenta referencias de origen y destino.
- [Git merge](https://git-scm.com/docs/git-merge) explica las limitaciones de recuperación con cambios locales.
- [Git diff](https://git-scm.com/docs/git-diff) distingue el ancestro común, el índice y el árbol de trabajo.
