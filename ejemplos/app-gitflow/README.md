# grupo/app-gitflow

Consumidor de ejemplo con GitFlow: `develop`, `release/*` y la rama por defecto como producción.

El include apunta a `/ci/gitflow/pipeline.yml`. Los values y las Applications de Argo CD están en `ejemplos/gitops/apps/app-gitflow`.

## Archivos de este ejemplo

| Archivo | Para qué |
| --- | --- |
| `.gitlab-ci.yml` | Include de `/ci/gitflow/pipeline.yml` en `v1.0.0` |
| `.gitlab-ci.component.yml` | La misma app usando el componente |
| `Dockerfile` | Imagen php-fpm de producción |
| `sonar-project.properties` | Project key y ruta del Clover |
| `composer.json`, `src/`, `tests/` | Esqueleto mínimo para que lint y test tengan qué ejecutar |

En un Symfony real conserva tu `composer.lock`, `bin/console`, `public/` y el resto del proyecto.

## Ramas que el pipeline espera

- `develop`: integración. QA se promociona sola.
- `release/*`: candidata. Staging se promociona sola en cada commit de la rama.
- rama por defecto (`main` en estos ejemplos): producción, job manual.
- merge request: lint, test, build; promote a desarrollo manual.

Protege `develop`, `release/*` y la rama por defecto. En `develop`, *push: No one*.

## Promoción

| Ambiente | Cuándo |
| --- | --- |
| Desarrollo | manual en el MR, en `develop` o en un pipeline web |
| QA | automático al mergear a `develop` |
| Staging | automático en cada pipeline de `release/*`; tag `RC1`, `RC2`, ... |
| Producción | manual en la rama por defecto o en un tag, con el mismo `RC` que staging |

## Tags de imagen

El repositorio no cambia. Desarrollo y QA usan `$CI_COMMIT_SHA`. Staging y producción usan `RC1`, `RC2`, etc. Un arreglo en `release/*` crea el siguiente RC; no reescribe el anterior.
