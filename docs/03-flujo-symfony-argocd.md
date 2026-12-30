# Flujo Symfony, GitLab CI y Argo CD

Esta es la idea de la [guía](guia-gitlab-cicd-symfony-argocd.md), partida en los tres repositorios que el diseño necesita.

```
grupo/app-symfony          infra/ci-templates           infra/gitops
 código + Dockerfile   →   jobs compartidos        →    values + Helm
 .gitlab-ci.yml corto      include / component          Applications Argo CD
         │                                                    │
         │ Kaniko publica imagen:$CI_COMMIT_SHA               │
         └──────── commit del tag ────────────────────────────┘
                                                              │
                                                              v
                                                           Argo CD
                                                              │
                                                              v
                                                         Kubernetes
```

GitLab construye, prueba y publica. El job de deploy **escribe Git**. Argo CD es quien aplica Helm al clúster. El runner no necesita kubeconfig.

## Orden en `main`

```
lint → phpunit → sonar → build-image → promote-staging → Argo sync staging
                                              │
                                              v
                                    promote-production (manual)
                                              │
                                              v
                                    Argo sync production (manual)
```

En un merge request solo corren `php-cs-fixer` y `phpunit`. SonarQube Community Build analiza la rama por defecto.

## Dónde está cada pieza

| Pieza | Ejemplo |
| --- | --- |
| Pipeline compartido | [`ejemplos/ci-templates/ci/symfony-argocd.yml`](../ejemplos/ci-templates/ci/symfony-argocd.yml) |
| Consumidor | [`ejemplos/app-symfony/.gitlab-ci.yml`](../ejemplos/app-symfony/.gitlab-ci.yml) |
| Imagen | [`ejemplos/app-symfony/Dockerfile`](../ejemplos/app-symfony/Dockerfile) |
| Chart y values | [`ejemplos/gitops/apps/app-symfony`](../ejemplos/gitops/apps/app-symfony) |
| Applications | [`ejemplos/gitops/argocd`](../ejemplos/gitops/argocd) |

## Contrato de la imagen

- Tag de despliegue: `$CI_COMMIT_SHA`
- El mismo tag se escribe primero en `values-staging.yaml` y, tras el job manual, en `values-production.yaml`
- Staging: Argo CD con `automated` sync
- Producción: promoción manual en GitLab y sync manual en Argo CD

## Rollback

El rollback es un commit en `infra/gitops` que restaura el SHA anterior. `kubectl rollout undo` pelea con `selfHeal` si Git sigue apuntando al tag nuevo.

Las migraciones Doctrine se ejecutan como hook `PreSync`. Si el Job falla, Argo no actualiza el Deployment.
