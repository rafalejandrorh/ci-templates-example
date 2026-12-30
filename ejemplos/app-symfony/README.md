# grupo/app-symfony

Repositorio de la aplicación. El pipeline vive en `infra/ci-templates`; aquí solo queda el include.

## Archivos de este ejemplo

| Archivo | Para qué |
| --- | --- |
| `.gitlab-ci.yml` | Include de `/ci/symfony-argocd.yml` en `v1.0.0` |
| `.gitlab-ci.component.yml` | La misma app usando el componente |
| `Dockerfile` | Imagen php-fpm de producción |
| `sonar-project.properties` | Project key y ruta del Clover |
| `composer.json`, `src/`, `tests/` | Esqueleto mínimo para que lint y test tengan qué ejecutar |

En un Symfony real conserva tu `composer.lock`, `bin/console`, `public/`, `phpunit.xml.dist` y el resto del proyecto. Ajusta `sonar.projectKey`.

El `Dockerfile` es el de la guía y espera esa aplicación completa: `composer.lock` y `bin/console cache:warmup`. El esqueleto PHP de esta carpeta sirve para leer lint y test; no sustituye un proyecto Symfony.

## Variables del proyecto

- `GITOPS_SSH_KEY` (File, Protected)
- `GITOPS_REPO` = `git@gitlab.ejemplo.tld:infra/gitops.git`
- `GITLAB_SSH_KNOWN_HOSTS`

`SONAR_HOST_URL` y `SONAR_TOKEN` pueden vivir en el grupo.

## Permiso sobre las plantillas

En `infra/ci-templates`, quien lance pipelines de esta app necesita rol Reporter o superior.

## GitOps

El chart y los values de esta app están en `ejemplos/gitops/apps/app-symfony`. El input `gitops_app_path` debe coincidir con esa carpeta.
