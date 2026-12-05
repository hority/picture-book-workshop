#!/bin/sh
set -eu
cd "$(dirname "$0")/../client"
npm run build:prod
