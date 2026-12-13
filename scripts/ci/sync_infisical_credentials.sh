#!/usr/bin/env bash
# Cria ou atualiza no cluster o Secret com as credenciais Universal Auth da
# identidade `czrm-mcp-saude` do Infisical (secrets.dados.rio). O
# InfisicalSecret de k8s/<ambiente>/infisical.yaml lê esse Secret para buscar
# as variáveis do app.
#
# Usado pelo deploy-staging.yaml e pelo release.yaml antes de mexer no Argo CD,
# com o kubectl já apontando para o cluster. A fonte das credenciais são os
# secrets INFISICAL_CLIENT_ID e INFISICAL_CLIENT_SECRET do repositório: para
# trocar o segredo de cliente, atualize-os no GitHub e rode o deploy.
#
# Os valores vão para o kubectl por arquivo, não por argumento, para não
# aparecerem na linha de comando.
#
# Variáveis:
#   INFISICAL_CLIENT_ID      obrigatória
#   INFISICAL_CLIENT_SECRET  obrigatória
#   K8S_NAMESPACE            obrigatória
#   SECRET_NAME              padrão: czrm-mcp-saude-infisical

set -euo pipefail

SECRET_NAME="${SECRET_NAME:-czrm-mcp-saude-infisical}"
K8S_NAMESPACE="${K8S_NAMESPACE:-}"

fail() {
  echo "::error::$*" >&2
  exit 1
}

[ -n "${INFISICAL_CLIENT_ID:-}" ] || fail "INFISICAL_CLIENT_ID vazio: configure o secret no repositório"
[ -n "${INFISICAL_CLIENT_SECRET:-}" ] || fail "INFISICAL_CLIENT_SECRET vazio: configure o secret no repositório"
[ -n "$K8S_NAMESPACE" ] || fail "K8S_NAMESPACE vazio"

# O namespace nasce no primeiro sync da Application do Argo CD
# (CreateNamespace=true). Sem ele, a Application ainda não existe.
kubectl get namespace "$K8S_NAMESPACE" >/dev/null 2>&1 \
  || fail "namespace ${K8S_NAMESPACE} não existe: crie a Application do Argo CD no infra antes do deploy"

umask 077
WORKDIR="$(mktemp -d "${RUNNER_TEMP:-/tmp}/infisical.XXXXXX")"
trap 'rm -rf "$WORKDIR"' EXIT
printf '%s' "$INFISICAL_CLIENT_ID" >"$WORKDIR/clientId"
printf '%s' "$INFISICAL_CLIENT_SECRET" >"$WORKDIR/clientSecret"

kubectl create secret generic "$SECRET_NAME" \
  --namespace "$K8S_NAMESPACE" \
  --from-file=clientId="$WORKDIR/clientId" \
  --from-file=clientSecret="$WORKDIR/clientSecret" \
  --dry-run=client -o yaml \
  | kubectl label --local -f - -o yaml app=czrm-mcp-saude app.kubernetes.io/managed-by=github-actions \
  | kubectl apply -f -

echo "Secret ${K8S_NAMESPACE}/${SECRET_NAME} sincronizado."
