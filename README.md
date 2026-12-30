# Ejemplos de CI/CD centralizado en GitLab

Paquete de ejemplos para copiar a `Documents/Backend/CICPC/gitlab-ci-cd`.

Muestra cómo:

1. Guardar plantillas de GitLab CI en un **repositorio central**.
2. Reutilizarlas desde **varios repositorios de código** con `include:project` o con un componente.
3. Aplicar el flujo de la guía [CI/CD con GitLab self-hosted](docs/guia-gitlab-cicd-symfony-argocd.md): Symfony, SonarQube, Kaniko, Helm y Argo CD.
4. Extender ese flujo a **cuatro ambientes**: desarrollo, QA, staging y producción.

Sustituye siempre `gitlab.ejemplo.tld`, `infra/ci-templates`, `grupo/app-symfony` e `infra/gitops` por tus paths reales.

## Cómo está organizado

```
docs/                         Explicación y la guía de origen
ejemplos/ci-templates/        Repo central de plantillas
ejemplos/app-symfony/         App Symfony que consume las plantillas
ejemplos/app-otra-symfony/    Segunda app: mismo pipeline, otros inputs
ejemplos/app-cuatro-ambientes/ Variante con desarrollo, QA, staging y producción
ejemplos/gitops/              Chart Helm, values por ambiente y Applications de Argo CD
scripts/validar-ejemplos.py   Comprueba que los YAML de ejemplo parsean
```

Cada carpeta bajo `ejemplos/` representa **un proyecto GitLab distinto**. No las mezcles en un solo repositorio de aplicación.

| Carpeta de ejemplo | Proyecto GitLab sugerido | Rol |
| --- | --- | --- |
| `ejemplos/ci-templates` | `infra/ci-templates` | Plantillas versionadas |
| `ejemplos/app-symfony` | `grupo/app-symfony` | Código + Dockerfile + `.gitlab-ci.yml` corto |
| `ejemplos/app-otra-symfony` | `grupo/otra-symfony` | Segundo consumidor |
| `ejemplos/app-cuatro-ambientes` | `grupo/app-cuatro-ambientes` | Consumidor con 4 ambientes |
| `ejemplos/gitops` | `infra/gitops` | Estado deseado del clúster |

## Arranque rápido

1. Crea el proyecto `infra/ci-templates` y sube el contenido de `ejemplos/ci-templates`.
2. Etiqueta una versión, por ejemplo `v1.0.0`. Protege el tag.
3. Crea `infra/gitops` con el contenido de `ejemplos/gitops`.
4. En cada aplicación, copia solo el `.gitlab-ci.yml` (y el `Dockerfile` / `sonar-project.properties` si aplica).
5. Da a los consumidores rol **Reporter** o superior sobre `infra/ci-templates`.
6. Configura las variables de la guía: `SONAR_HOST_URL`, `SONAR_TOKEN`, `GITOPS_SSH_KEY`, `GITOPS_REPO`, `GITLAB_SSH_KNOWN_HOSTS`.

El `.gitlab-ci.yml` de una aplicación queda así:

```yaml
include:
  - project: "infra/ci-templates"
    ref: "v1.0.0"
    file: "/ci/symfony-argocd.yml"
    inputs:
      gitops_app_path: "apps/app-symfony"
      staging_url: "https://staging.app.ejemplo.tld"
      production_url: "https://app.ejemplo.tld"
```

Fija siempre `ref` a un tag o a un SHA. Un include a `main` hace que un cambio de plantilla llegue a todos los pipelines a la vez.

## Validar los ejemplos en local

```sh
python3 -m pip install pyyaml
python3 scripts/validar-ejemplos.py
```

Eso comprueba sintaxis YAML de pipelines, values y Applications. Los templates Helm usan sintaxis Go y se validan con `helm template`. Nada de esto sustituye el Pipeline editor de GitLab ni un pipeline real en tu instancia.

## Qué leer después

- [Centralizar plantillas](docs/01-centralizacion-de-plantillas.md)
- [Usarlas en repositorios de código](docs/02-uso-en-repositorios.md)
- [Flujo Symfony + Argo CD](docs/03-flujo-symfony-argocd.md)
- [Cuatro ambientes](docs/04-cuatro-ambientes.md)
- [Guía original](docs/guia-gitlab-cicd-symfony-argocd.md)
