# Usar las plantillas en repositorios de código

Cada aplicación conserva su propio proyecto GitLab. El pipeline se arma al incluir archivos del repo central.

## Repositorio mínimo

En `grupo/app-symfony`, el archivo `.gitlab-ci.yml` de [`ejemplos/app-symfony`](../ejemplos/app-symfony/.gitlab-ci.yml) solo declara el include y los inputs de esa app.

GitLab:

1. Descarga `/ci/symfony-argocd.yml` desde `infra/ci-templates` en el `ref` indicado.
2. Resuelve los includes anidados **dentro del repo de plantillas**.
3. Fusiona el resultado con el `.gitlab-ci.yml` de la aplicación.
4. Crea el pipeline.

El job corre en el runner de la aplicación, con el código de la aplicación. El include no clona el repo de plantillas en el workspace, salvo los YAML.

## Segunda aplicación

[`ejemplos/app-otra-symfony`](../ejemplos/app-otra-symfony/.gitlab-ci.yml) incluye el mismo archivo y cambia solo:

- `gitops_app_path`: `apps/otra-symfony`
- las URLs de staging y producción

Así se ve el valor de centralizar: un arreglo en PHPUnit o en Kaniko se publica una vez y cada app lo adopta al subir el `ref`.

## Sobrescribir un job

El `.gitlab-ci.yml` local puede ajustar un job incluido. Los mapas se fusionan; los arrays como `script` y `rules` se reemplazan enteros.

```yaml
include:
  - project: "infra/ci-templates"
    ref: "v1.0.0"
    file: "/ci/symfony-argocd.yml"
    inputs:
      gitops_app_path: "apps/app-symfony"
      staging_url: "https://staging.app.ejemplo.tld"
      production_url: "https://app.ejemplo.tld"

phpunit:
  variables:
    APP_ENV: test
```

Si una app necesita reescribir casi todo el job, esa app probablemente necesita otro template, no un override permanente.

## Permisos entre proyectos

| Relación | Permiso |
| --- | --- |
| App → `infra/ci-templates` | Reporter o superior para quien lanza el pipeline |
| App → librerías Composer privadas | Job token o deploy key, como en la guía |
| CI → `infra/gitops` | Deploy key con escritura |
| Argo CD → `infra/gitops` | Deploy key o token de solo lectura |

`include:remote` por HTTPS no autentica contra un proyecto privado. Para plantillas internas usa `include:project` o `include:component`.

## Comprobar el include

1. **Build → Pipeline editor**: la vista *Full configuration* muestra el YAML fusionado.
2. Confirma que aparecen `php-cs-fixer`, `phpunit`, `sonarqube-check`, `build-image` y los jobs `promote-*`.
3. En un merge request solo deben correr lint y test, igual que en la guía.
