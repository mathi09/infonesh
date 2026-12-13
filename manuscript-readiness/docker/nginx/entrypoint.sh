#!/bin/sh
# Chooses the nginx configuration: HTTPS once a certificate exists for $DOMAIN, otherwise an HTTP-only
# configuration that answers Let's Encrypt's challenge so the first certificate can be issued.
set -eu
: "${DOMAIN:?DOMAIN is not set}"
if [ -f "/etc/letsencrypt/live/${DOMAIN}/fullchain.pem" ]; then
  template=/etc/nginx/mr/https.conf.template
else
  echo "No certificate for ${DOMAIN} yet: serving HTTP only until certbot has run (docs/deployment.md)." >&2
  template=/etc/nginx/mr/http.conf.template
fi
envsubst '${DOMAIN}' < "$template" > /etc/nginx/conf.d/default.conf
exec nginx -g 'daemon off;'
