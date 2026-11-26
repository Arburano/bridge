#!/usr/bin/env bash
if git status --porcelain TASKS.md | grep -q "TASKS.md"; then
  echo "TASKS.md змінено локально, але не закомічено/не запушено. Закоміть і запуш перед завершенням ходу." >&2
  exit 2
fi
exit 0
