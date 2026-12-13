#!/usr/bin/env bash
# Grava num manifesto de k8s/ a imagem (tag@digest) que o deploy vai implantar
# e publica o commit na branch padrão. Adaptado do commit_staging_image.sh do
# app-mcp-server, sem nome de repositório nem de branch fixos no código.
#
# O manifesto é editado sobre um worktree da ponta atual da branch, e o push é
# refeito com fetch novo quando perde a corrida para outro commit. Se nenhuma
# tentativa entrar, o script falha e o deploy para antes de mexer no cluster.
# O checkout de onde o script roda não é alterado.
#
# Variáveis:
#   IMAGE_NAME       obrigatória: ghcr.io/<owner>/<repo> (sem tag)
#   FULL_IMAGE       obrigatória: ${IMAGE_NAME}:<tag>@sha256:<digest>
#   BRANCH           obrigatória: branch onde o commit entra (a padrão do repo)
#   MANIFEST         padrão: k8s/staging/resources.yaml
#   IMAGE_COMMENT    padrão: Updated by deploy-staging workflow
#   COMMIT_MESSAGE   padrão: chore: update staging image to <sha curto>
#   DEPLOYED_SHA     padrão: GITHUB_SHA, senão HEAD
#   REMOTE           padrão: origin
#   MAX_ATTEMPTS     padrão: 5
#   RETRY_DELAY      segundos base entre tentativas (cresce a cada uma); padrão: 5

set -euo pipefail

IMAGE_NAME="${IMAGE_NAME:-}"
FULL_IMAGE="${FULL_IMAGE:-}"
BRANCH="${BRANCH:-}"
MANIFEST="${MANIFEST:-k8s/staging/resources.yaml}"
IMAGE_COMMENT="${IMAGE_COMMENT:-Updated by deploy-staging workflow}"
COMMIT_MESSAGE="${COMMIT_MESSAGE:-}"
REMOTE="${REMOTE:-origin}"
MAX_ATTEMPTS="${MAX_ATTEMPTS:-5}"
RETRY_DELAY="${RETRY_DELAY:-5}"

fail() {
  echo "::error::$*" >&2
  exit 1
}

# IMAGE_NAME entra no regex e no `sed` abaixo: só caracteres de nome de imagem.
if [[ ! "$IMAGE_NAME" =~ ^[a-z0-9.-]+(/[a-z0-9._-]+)+$ ]]; then
  fail "IMAGE_NAME inválida ou vazia: esperado registro/owner/repo em minúsculas"
fi
image_re="${IMAGE_NAME//./\\.}"
if [[ ! "$FULL_IMAGE" =~ ^${image_re}:[A-Za-z0-9._-]+@sha256:[0-9a-f]{64}$ ]]; then
  fail "FULL_IMAGE inválida ou vazia: esperado ${IMAGE_NAME}:<tag>@sha256:<digest>"
fi
if [[ ! "$BRANCH" =~ ^[A-Za-z0-9._/-]+$ ]]; then
  fail "BRANCH inválida ou vazia"
fi
if [[ ! "$MAX_ATTEMPTS" =~ ^[1-9][0-9]*$ ]]; then
  fail "MAX_ATTEMPTS deve ser um inteiro positivo"
fi
if [[ ! "$RETRY_DELAY" =~ ^[0-9]+$ ]]; then
  fail "RETRY_DELAY deve ser um inteiro não negativo"
fi
if [[ ! "$MANIFEST" =~ ^[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*$ || "/${MANIFEST}/" == */../* ]]; then
  fail "MANIFEST inválido: esperado um caminho relativo dentro do repositório"
fi
if [[ ! "$IMAGE_COMMENT" =~ ^[A-Za-z0-9\ ._-]+$ ]]; then
  fail "IMAGE_COMMENT inválido: só letras, dígitos, espaço, ponto, hífen e sublinhado"
fi
if [[ "$COMMIT_MESSAGE" == *$'\n'* || "$COMMIT_MESSAGE" == *$'\r'* ]]; then
  fail "COMMIT_MESSAGE deve ter uma linha só"
fi

if [ -z "$COMMIT_MESSAGE" ]; then
  DEPLOYED_SHA="${DEPLOYED_SHA:-${GITHUB_SHA:-$(git rev-parse HEAD)}}"
  COMMIT_MESSAGE="chore: update staging image to $(git rev-parse --short "${DEPLOYED_SHA}^{commit}")"
fi
IMAGE_LINE="image: ${FULL_IMAGE}  # ${IMAGE_COMMENT}"

WORKTREE="$(mktemp -d)"
cleanup() {
  git worktree remove --force "$WORKTREE" >/dev/null 2>&1 || true
  rm -rf "$WORKTREE"
}
trap cleanup EXIT

retry_or_fail() {
  if [ "$attempt" -ge "$MAX_ATTEMPTS" ]; then
    fail "$1 em ${MAX_ATTEMPTS} tentativas; o manifesto não foi atualizado"
  fi
  local delay=$((RETRY_DELAY * attempt))
  echo "$1; nova tentativa em ${delay}s com fetch novo."
  sleep "$delay"
  attempt=$((attempt + 1))
}

attempt=1
while true; do
  echo "Tentativa ${attempt}/${MAX_ATTEMPTS}: ${MANIFEST} sobre ${REMOTE}/${BRANCH}"
  if ! git fetch --quiet "$REMOTE" "+refs/heads/${BRANCH}:refs/remotes/${REMOTE}/${BRANCH}"; then
    retry_or_fail "fetch de ${REMOTE}/${BRANCH} falhou"
    continue
  fi
  tip="$(git rev-parse "refs/remotes/${REMOTE}/${BRANCH}^{commit}")"
  if [ ! -e "${WORKTREE}/.git" ]; then
    git worktree add --quiet --detach "$WORKTREE" "$tip"
  else
    git -C "$WORKTREE" reset --quiet --hard "$tip"
  fi

  target="${WORKTREE}/${MANIFEST}"
  [ -f "$target" ] || fail "${MANIFEST} não existe em ${REMOTE}/${BRANCH}"
  grep -qF "image: ${IMAGE_NAME}:" "$target" \
    || fail "${MANIFEST} não tem a linha de imagem de ${IMAGE_NAME}"

  # `sed -i.bak` funciona no GNU e no BSD.
  sed -i.bak "s|image: ${IMAGE_NAME}:.*|${IMAGE_LINE}|" "$target"
  rm -f "${target}.bak"
  git -C "$WORKTREE" add -- "$MANIFEST"
  if git -C "$WORKTREE" diff --cached --quiet; then
    echo "${MANIFEST} já referencia ${FULL_IMAGE} em ${REMOTE}/${BRANCH}; nada a commitar."
    exit 0
  fi

  # `[skip ci]`: o push sai com a deploy key e, sem isto, dispararia outro
  # deploy-staging, que cancela o deploy em andamento (mesmo grupo de
  # concurrency).
  git -C "$WORKTREE" commit --quiet -m "$COMMIT_MESSAGE [skip ci]"
  if git -C "$WORKTREE" push "$REMOTE" "HEAD:refs/heads/${BRANCH}"; then
    echo "Publicado: $(git -C "$WORKTREE" rev-parse --short HEAD) ${COMMIT_MESSAGE}"
    exit 0
  fi

  retry_or_fail "push de ${MANIFEST} para ${REMOTE}/${BRANCH} recusado"
done
