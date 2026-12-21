#!/usr/bin/env bash
# Calcule la prochaine version de Cap VAE (SemVer) à partir des commits Conventional Commits
# qui touchent cap-vae/ depuis le dernier tag cap-vae-vX.Y.Z.
#   feat: ...            -> version mineure
#   fix:, perf:, ...     -> correctif
#   feat!: / BREAKING CHANGE -> version majeure (mineure tant qu'on est en 0.x)
#   docs:, test:, ci:, chore:, build:, style:, refactor: seuls -> pas de nouvelle version
# Écrit dans $GITHUB_OUTPUT (ou sur la sortie standard) : version, tag, code, notes.
set -euo pipefail

prefixe="cap-vae-v"
cd "$(git rev-parse --show-toplevel)"
dossier="${1:-cap-vae}"
dernier=$(git tag --list "${prefixe}*" --sort=-v:refname | head -n1)
if [ -n "$dernier" ]; then
  base="${dernier#"$prefixe"}"
  plage="$dernier..HEAD"
else
  base="0.0.0"
  plage="HEAD"
fi

sujets=$(git log --no-merges --format='%s' $plage -- "$dossier" ':!*.md' || true)
corps=$(git log --no-merges --format='%B' $plage -- "$dossier" ':!*.md' || true)

re_type='^([a-z]+)(\([^)]*\))?(!)?: '
niveau=0   # 0 rien, 1 correctif, 2 mineure, 3 majeure
nouveautes=""; corrections=""; autres=""
while IFS= read -r s; do
  [ -z "$s" ] && continue
  if [[ "$s" =~ $re_type ]]; then
    type="${BASH_REMATCH[1]}"; casse="${BASH_REMATCH[3]}"
    texte="${s#*: }"
  else
    type="autre"; casse=""; texte="$s"
  fi
  texte="$(printf '%s' "${texte:0:1}" | tr '[:lower:]' '[:upper:]')${texte:1}"
  if [ -n "$casse" ]; then n=3
  else case "$type" in
    feat) n=2 ;;
    fix|perf|autre) n=1 ;;
    *) n=0 ;;
  esac; fi
  [ "$n" -gt "$niveau" ] && niveau=$n
  case "$type" in
    feat) nouveautes+="- ${texte}"$'\n' ;;
    fix|perf) corrections+="- ${texte}"$'\n' ;;
    autre) autres+="- ${texte}"$'\n' ;;
  esac
done <<< "$sujets"
if grep -q '^BREAKING CHANGE' <<< "$corps"; then niveau=3; fi

IFS=. read -r maj min cor <<< "$base"
if [ -z "$dernier" ] && [ "$niveau" -gt 0 ]; then
  maj=0; min=1; cor=0            # première version publiée
else
  case "$niveau" in
    3) if [ "$maj" -eq 0 ]; then min=$((min + 1)); cor=0; else maj=$((maj + 1)); min=0; cor=0; fi ;;
    2) min=$((min + 1)); cor=0 ;;
    1) cor=$((cor + 1)) ;;
  esac
fi

if [ "$niveau" -eq 0 ]; then version=""; else version="$maj.$min.$cor"; fi
code=$(( maj * 1000000 + min * 1000 + cor ))

notes=""
[ -n "$nouveautes" ] && notes+=$'### Nouveautés\n'"$nouveautes"$'\n'
[ -n "$corrections" ] && notes+=$'### Corrections\n'"$corrections"$'\n'
[ -n "$autres" ] && notes+=$'### Autres changements\n'"$autres"$'\n'

sortie="${GITHUB_OUTPUT:-/dev/stdout}"
{
  echo "version=$version"
  echo "tag=${version:+$prefixe$version}"
  echo "code=$code"
  echo "precedente=${dernier#"$prefixe"}"
  echo "notes<<FIN_NOTES"
  printf '%s' "$notes"
  echo "FIN_NOTES"
} >> "$sortie"
