#!/usr/bin/env bash
# Run a command with a time limit and treat hitting the limit as a normal
# stop, so the cells after it (push checkpoints, push results) still run.
#
# usage: timebox.sh DURATION command [args...]        DURATION as for timeout, e.g. 9h or 30m
#        timebox.sh --until EPOCH command [args...]   stop at that Unix time; the notebooks set
#                                                     SESSION_DEADLINE in their first cell
#
# timeout signals the whole process group, so the trainer and its dataloader
# workers die together; the two-minute grace period lets a checkpoint that is
# mid-write finish before SIGKILL.
set -uo pipefail
duration=${1:?duration}; shift
if [ "$duration" = --until ]; then
    deadline=${1:?epoch seconds}; shift
    left=$(( deadline - $(date +%s) ))
    if [ "$left" -lt 60 ]; then
        echo "less than a minute left before the session deadline; not starting: $*"
        exit 0
    fi
    duration=${left}s
fi
[ $# -gt 0 ] || { echo "usage: timebox.sh DURATION|--until EPOCH command..." >&2; exit 1; }
echo "time box $duration starts $(date -u +%H:%M:%SZ): $*"
timeout --signal=TERM --kill-after=120 "$duration" "$@"
status=$?
if [ "$status" = 124 ] || [ "$status" = 137 ]; then
    echo "stopped at the time box ($(date -u +%H:%M:%SZ)); run the notebook again to resume"
    exit 0
fi
exit "$status"
