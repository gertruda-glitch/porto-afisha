#!/bin/zsh
# Двойной щелчок: собрать свежие данные и открыть афишу в браузере.
cd "$(dirname "$0")"
~/.venvs/porto-afisha/bin/python -W ignore -m collector.collect
open site/index.html
