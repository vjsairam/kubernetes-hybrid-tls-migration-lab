#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export PATH="$PWD/.local/bin:$PATH"
node=kindest/node:v1.35.8@sha256:07b2536e30b803ed61d1677a79df6115f798ce64c80f9e22f6ed45afd09323c0
mkdir -p .local
state=$(mktemp -d "$PWD/.local/run.XXXXXXXX")
export KUBECONFIG="$state/cluster.kubeconfig"
name="hybrid-$(openssl rand -hex 5)"
export LAB_CONTEXT="kind-$name"
cleanup() {
    if kind delete cluster --name "$name" --kubeconfig "$KUBECONFIG"; then
        rm -rf -- "$state"
    else
        echo "Cleanup failed for $name in $state" >&2
        exit 1
    fi
}
trap cleanup EXIT
echo "Creating $name"
kind create cluster --name "$name" --image "$node" --kubeconfig "$KUBECONFIG" --wait 120s
for image in nginx@sha256:83cc137be6094da4a311e2882a048eb15d463ff06250f4c05dd611d27468bdce python@sha256:9d944bbbe74e157fd2489f44c5217fdf29c5edde90a11f1a99626570ae0ce193; do
    tag="hybrid-lab/${image%@*}:${image: -12}"
    docker image inspect "$image" >/dev/null 2>&1 || docker pull "$image"
    docker tag "$image" "$tag"
    kind load docker-image --name "$name" "$tag"
done
kubectl --context "$LAB_CONTEXT" create namespace migration
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj '/CN=edge' \
    -addext 'subjectAltName=DNS:edge,DNS:candidate' \
    -addext 'basicConstraints=critical,CA:FALSE' -addext 'extendedKeyUsage=serverAuth' \
    -keyout "$state/tls.key" -out "$state/tls.crt" 2>"$state/openssl.log"
k=(kubectl --context "$LAB_CONTEXT" -n migration)
"${k[@]}" create secret tls lab-cert --key="$state/tls.key" --cert="$state/tls.crt"
"${k[@]}" create configmap lab-trust --from-file="$state/tls.crt"
python3 -m scripts.rehearse "$@"
