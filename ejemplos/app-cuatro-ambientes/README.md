# grupo/app-cuatro-ambientes

Misma centralización, con promoción a desarrollo, QA, staging y producción.

El include apunta a `/ci/symfony-argocd-cuatro-ambientes.yml`. Los values y las Applications de Argo CD están en `ejemplos/gitops`.

Producción sigue siendo manual. Los tres ambientes anteriores se actualizan en cadena con el mismo `$CI_COMMIT_SHA`.
