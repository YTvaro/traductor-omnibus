# Publicar el repositorio

Lista para quien mantiene el proyecto. Se hace una vez.

## 1. Rellenar los datos

| Texto | Archivos | Qué poner |
| --- | --- | --- |
| `TU_CONTACTO` | `CODE_OF_CONDUCT.md`, `SECURITY.md` | Un contacto público. Mejor uno que no sea tu correo personal |

El enlace de `config.yml` supone que el repositorio se llama `traductor-omnibus`. `LICENSE` nombra a los «Autores de Traductor Omnibus»; puedes poner tu nombre o tu usuario.

## 2. Subirlo

Crea el repositorio vacío y privado y sube estos archivos con un historial nuevo. No subas el script original, los `.diff` ni las carpetas de trabajo: contienen datos personales.

Antes del primer commit, comprueba qué correo quedará a la vista. GitHub ofrece una dirección `noreply` en **Settings > Emails**.

Mira en **Actions** que las pruebas pasan, también en Windows, antes de hacerlo público.

## 3. Proteger `main`

En el plan gratuito, las reglas solo funcionan en repositorios públicos ([documentación](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets)). Actívalas en cuanto lo publiques, en **Settings > Rules > Rulesets > New branch ruleset**:

- Estado **Active**, aplicado a la rama por defecto.
- **Restrict deletions** y **Block force pushes**.
- **Require a pull request before merging**, con una aprobación y revisión obligatoria de los propietarios del código (CODEOWNERS).
- **Dismiss stale pull request approvals when new commits are pushed**.
- **Require status checks to pass before merging**, con `todo-correcto`.
- En **Bypass list**, añade el rol de administrador solo para pull requests. GitHub no deja aprobar un pull request propio, y sin esto no podrías fusionar los tuyos.

## 4. Seguridad

En **Settings > Advanced Security**, activa **Private vulnerability reporting** ([documentación](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/configure-vulnerability-reporting/configure-for-a-repository)) y las alertas de Dependabot.

En **Settings > Actions > General**, exige aprobación para ejecutar los flujos de colaboradores externos.

## 5. Primera versión

Pon la fecha en `CHANGELOG.md`, crea la etiqueta `v0.1.0` y publica la versión en **Releases**.
