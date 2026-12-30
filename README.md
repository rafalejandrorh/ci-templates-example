# CI/CD GitFlow con GitLab, Symfony y Argo CD

Ejemplo de pipeline GitFlow centralizado: `develop`, `release/*` y producción en la rama por defecto.

Sustituye siempre `gitlab.ejemplo.tld`, `infra/ci-templates`, `grupo/app-gitflow` e `infra/gitops` por tus paths reales.

## Cómo está organizado

```
docs/flujo-gitflow.md         Flujo de promoción, tags y Argo CD
ejemplos/ci-templates/        Repo central de plantillas
ejemplos/app-gitflow/         App Symfony que consume las plantillas
ejemplos/gitops/              Chart Helm, values por ambiente y Applications de Argo CD
scripts/validar-ejemplos.py   Comprueba que los YAML de ejemplo parsean
```

Cada carpeta bajo `ejemplos/` representa **un proyecto GitLab distinto**.

| Carpeta de ejemplo | Proyecto GitLab sugerido | Rol |
| --- | --- | --- |
| `ejemplos/ci-templates` | `infra/ci-templates` | Plantillas versionadas |
| `ejemplos/app-gitflow` | `grupo/app-gitflow` | Código + Dockerfile + `.gitlab-ci.yml` corto |
| `ejemplos/gitops` | `infra/gitops` | Estado deseado del clúster |

## Arranque rápido

1. Crea el proyecto `infra/ci-templates` y sube el contenido de `ejemplos/ci-templates`.
2. Etiqueta una versión, por ejemplo `v1.0.0`. Protege el tag.
3. Crea `infra/gitops` con el contenido de `ejemplos/gitops`.
4. En la aplicación, copia el contenido de `ejemplos/app-gitflow`.
5. Da a los consumidores rol **Reporter** o superior sobre `infra/ci-templates`.
6. Configura `SONAR_HOST_URL`, `SONAR_TOKEN`, `GITOPS_SSH_KEY`, `GITOPS_REPO` y `GITLAB_SSH_KNOWN_HOSTS`.

El `.gitlab-ci.yml` de la aplicación queda así:

```yaml
include:
  - project: "infra/ci-templates"
    ref: "v1.0.0"
    file: "/ci/gitflow/pipeline.yml"
    inputs:
      gitops_app_path: "apps/app-gitflow"
      development_url: "https://development.gitflow.ejemplo.tld"
      qa_url: "https://qa.gitflow.ejemplo.tld"
      staging_url: "https://staging.gitflow.ejemplo.tld"
      production_url: "https://gitflow.ejemplo.tld"
```

Fija siempre `ref` a un tag o a un SHA. Un include a `main` hace que un cambio de plantilla llegue a todos los pipelines a la vez.

## Validar los ejemplos en local

```sh
python3 -m pip install pyyaml
python3 scripts/validar-ejemplos.py
```

Eso comprueba sintaxis YAML de pipelines, values y Applications. Los templates Helm usan sintaxis Go y se validan con `helm template`.

## Qué leer después

- [Flujo GitFlow](docs/flujo-gitflow.md)
