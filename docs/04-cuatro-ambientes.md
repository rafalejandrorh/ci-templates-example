# Cuatro ambientes con el mismo repositorio central

Desarrollo, QA, staging y producción son destinos de despliegue. Siguen usando **un** repo de plantillas.

La guía original promociona staging y producción. La variante de cuatro ambientes añade desarrollo y QA con el mismo patrón GitOps: un values por ambiente y una Application de Argo CD por ambiente.

## Cadena de promoción

Se construye la imagen **una vez**. Cada job escribe el mismo `$CI_COMMIT_SHA` en el values de su ambiente.

```
build-image
    → promote-development   (automático en main)
    → promote-qa            (automático)
    → promote-staging       (automático)
    → promote-production    (manual)
```

Argo CD:

| Ambiente | Application | Sync |
| --- | --- | --- |
| Desarrollo | `app-cuatro-ambientes-development` | automático |
| QA | `app-cuatro-ambientes-qa` | automático |
| Staging | `app-cuatro-ambientes-staging` | automático |
| Producción | `app-cuatro-ambientes-production` | manual |

## Tiers de GitLab

| Ambiente | `environment.name` | `deployment_tier` |
| --- | --- | --- |
| Desarrollo | `development` | `development` |
| QA | `qa` | `testing` |
| Staging | `staging` | `staging` |
| Producción | `production` | `production` |

Declara `deployment_tier` de forma explícita. En Premium/Ultimate, protege staging y producción.

## Qué cambia en los ejemplos

- Plantilla: [`ejemplos/ci-templates/ci/symfony-argocd-cuatro-ambientes.yml`](../ejemplos/ci-templates/ci/symfony-argocd-cuatro-ambientes.yml)
- Consumidor: [`ejemplos/app-cuatro-ambientes/.gitlab-ci.yml`](../ejemplos/app-cuatro-ambientes/.gitlab-ci.yml)
- Values: [`ejemplos/gitops/apps/app-cuatro-ambientes`](../ejemplos/gitops/apps/app-cuatro-ambientes)

Los secretos siguen fuera de Git. Cada namespace (`development`, `qa`, `staging`, `production`) tiene su propio Secret `app-symfony-secrets` y el pull secret `gitlab-registry`.

## Versionar plantillas con cuatro ambientes

Una versión nueva del repo central se prueba primero en desarrollo y QA. Staging y producción pueden quedarse en el tag anterior hasta que esa cadena esté verde.

El `ref` del include lo elige cada aplicación. El repo central no empuja la versión nueva a los consumidores.
