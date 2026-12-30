# Flujo GitFlow con develop, release y producción

Este repositorio muestra un pipeline GitFlow para Symfony, GitLab CI, Kaniko, Helm y Argo CD.

Sirve cuando el equipo integra en `develop`, corta `release/*` y deja producción en la rama por defecto (`main` en estos archivos).

## Promoción

Cada ambiente depende de un evento de Git. El repositorio de la imagen es uno solo. Cambia el **tag**:

| Ambiente | Tag de `image.tag` |
| --- | --- |
| Desarrollo | `$CI_COMMIT_SHA` |
| QA | `$CI_COMMIT_SHA` |
| Staging | `RC1`, `RC2`, ... |
| Producción | el mismo `RC` que staging |

Kaniko publica `$CI_COMMIT_SHA`. Si ese tag ya está en el registry, `build-image` lo reutiliza. En `release/*`, `tag-rc` retaggea esa imagen como el siguiente `RC` libre. Si el SHA ya tenía un `RC`, lo reutiliza y no pisa un `RC` anterior.

```
merge request
    → lint + phpunit + build
    → promote-development   (manual, opcional; tag = SHA)

merge a develop
    → lint + phpunit + build
    → promote-qa            (automático; tag = SHA)
    → promote-development   (manual; tag = SHA)

pipeline en release/*
    → lint + phpunit + build o reutilizar imagen
    → tag-rc                (RC1, RC2, ... sobre el mismo digest)
    → promote-staging       (automático; tag = RC)

merge a main o tag
    → lint + phpunit + sonar + build o reutilizar imagen
    → promote-production    (manual; tag = el RC que ya tiene staging)
```

SonarQube Community Build analiza solo la rama por defecto. En `develop`, `release/*` y merge requests el build espera a PHPUnit; el `needs` de Sonar es opcional.

## Qué hay que proteger

| Ref | Motivo |
| --- | --- |
| `develop` | QA se actualiza en cada pipeline de esa rama. *Push: No one*. |
| `release/*` | Staging sigue a la candidata, incluidos los arreglos posteriores al corte. |
| rama por defecto | Producción y, en Community, SonarQube. |
| tags `v*` | Pueden habilitar el job manual de producción. |

`GITOPS_SSH_KEY` es variable protected. En GitLab, un merge request desde una rama no protegida **no** recibe variables protected. Si quieres el promote manual a desarrollo desde el MR, esa clave tiene que estar disponible en esos pipelines, o limita el promote de desarrollo a `develop` y a pipelines web sobre ramas protegidas.

## Argo CD

| Ambiente | Application | Namespace | Sync |
| --- | --- | --- | --- |
| Desarrollo | `app-gitflow-development` | `development` | automático |
| QA | `app-gitflow-qa` | `qa` | automático |
| Staging | `app-gitflow-staging` | `staging` | automático |
| Producción | `app-gitflow-production` | `production` | manual |

Producción no se promociona si `values-staging.yaml` no tiene un tag `RC` publicado en el registry. El job de GitLab sigue siendo manual, y Argo CD de producción también. Un commit nuevo en `release/*` genera el siguiente `RC`; no se reescribe `RC1` con otro digest.

## Qué archivos usa

- Plantilla: [`ejemplos/ci-templates/ci/gitflow/pipeline.yml`](../ejemplos/ci-templates/ci/gitflow/pipeline.yml)
- Componente: [`ejemplos/ci-templates/templates/symfony-argocd-gitflow.yml`](../ejemplos/ci-templates/templates/symfony-argocd-gitflow.yml)
- Consumidor: [`ejemplos/app-gitflow/.gitlab-ci.yml`](../ejemplos/app-gitflow/.gitlab-ci.yml)
- Values: [`ejemplos/gitops/apps/app-gitflow`](../ejemplos/gitops/apps/app-gitflow)
