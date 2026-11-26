#!/usr/bin/env bash
# tmux-window.sh — create, list, rename and close the tmux windows and panes an agent owns.
#
#   tmux-window.sh new    NAME [-c DIR]                  create a named, detached window
#   tmux-window.sh split  NAME [-h] [-l SIZE] [-t TARGET] create a named pane (default: next to the agent)
#   tmux-window.sh ls                                    list what an agent created
#   tmux-window.sh rename TARGET NAME                    rename an agent-created window
#   tmux-window.sh close  TARGET|NAME                    close an agent-created pane or window
#
# `new` and `split` are challenged. The first call creates nothing: it prints a question and a
# single-use code, then exits 3. Repeat the same command with `--confirm CODE --reason "..."`.
# The challenge is there to stop a reflex, not to authorise anything. Reading it should make the
# caller ask whether an existing idle pane would do. The script never calls pi or asks the user.
#
# Only things this script created (marked @agent-owner / @agent-window) can be renamed, split into or
# closed. A user's window is never touched, and an agent never closes its own pane.
#
# Exit: 0 ok, 1 refused or bad usage, 3 challenge issued.
# Requires: bash >=4.2, tmux, sha256sum.

set -euo pipefail

readonly CHALLENGE_DIR="${TMPDIR:-/tmp}/tmux-window-challenge.${UID}"
readonly TTL="${TMUX_WINDOW_CHALLENGE_TTL:-300}"
readonly RESERVED=" bash window new agent "

usage() {
    cat >&2 <<EOF
Usage: ${0##*/} [-S SOCKET] [-s SESSION] new NAME [-c DIR] [--confirm CODE --reason TEXT]
       ${0##*/} [-S SOCKET] split NAME [-h] [-l SIZE] [-t TARGET] [--confirm CODE --reason TEXT]
       ${0##*/} [-S SOCKET] ls
       ${0##*/} [-S SOCKET] rename TARGET NAME
       ${0##*/} [-S SOCKET] close TARGET|NAME
EOF
    exit 1
}

die() { printf '%s: %s\n' "${0##*/}" "$*" >&2; exit 1; }

SOCKET=()
FOREIGN_SESSION=
while [[ ${1-} == -S || ${1-} == -s ]]; do
    [[ -n ${2-} ]] || usage
    if [[ $1 == -S ]]; then SOCKET=(-S "$2"); else FOREIGN_SESSION=$2; fi
    shift 2
done
tm() { tmux "${SOCKET[@]}" "$@"; }

[[ -n ${1-} ]] || usage
readonly SUB=$1
shift
case ${SUB} in new | split | ls | rename | close) ;; *) usage ;; esac

[[ -n ${TMUX_PANE-} ]] || die "TMUX_PANE is not set: run this from inside the agent's own tmux pane"
if [[ -n ${FOREIGN_SESSION} ]]; then
    # The caller's pane lives on another tmux server, so its id means nothing here: work in the
    # named session instead, and record the caller as "foreign:<pane>" in the owner marker.
    [[ ${SUB} != split ]] || die "split needs the caller's own window: not available with -s"
    tm has-session -t "=${FOREIGN_SESSION}" 2>/dev/null || die "no tmux session '${FOREIGN_SESSION}' on this server"
    readonly AGENT_PANE="foreign:${TMUX_PANE}"
    SESSION=${FOREIGN_SESSION}
else
    readonly AGENT_PANE=${TMUX_PANE}
    SESSION=$(tm display-message -p -t "${AGENT_PANE}" '#{session_name}') || die "cannot reach tmux"
fi
readonly SESSION

valid_name() {
    local n=$1
    [[ ${n} =~ ^[a-z][a-z0-9-]{0,9}$ ]] || return 1
    [[ ${RESERVED} != *" ${n} "* ]]
}

check_name() {
    [[ -n ${1-} ]] || die "a NAME is required"
    valid_name "$1" || die "bad name '$1': 1-10 chars, lowercase letters, digits and hyphens, starting with a letter; not one of:${RESERVED}"
}

# ---- ownership --------------------------------------------------------------

pane_label() { tm display-message -p -t "$1" '#{@agent-label}'; }
pane_owned() { [[ -n $(tm display-message -p -t "$1" '#{@agent-owner}') ]]; }
window_owned() { [[ -n $(tm display-message -p -t "$1" '#{@agent-window}') ]]; }

# Print the pane id of target (N, N.P) or of a name an agent gave a pane; fail when unknown.
resolve() {
    local t=$1 id
    if [[ ${t} =~ ^[0-9]+(\.[0-9]+)?$ ]]; then
        id=$(tm display-message -p -t "${SESSION}:${t}" '#{pane_id}' 2>/dev/null) || return 1
        printf '%s\n' "${id}"
        return 0
    fi
    local pid label
    while read -r pid label; do
        [[ ${label} == "${t}" ]] && { printf '%s\n' "${pid}"; return 0; }
    done < <(tm list-panes -s -t "${SESSION}" -F '#{pane_id} #{@agent-label}')
    return 1
}

# Print "INDEX.PANE" of a pane id.
target_of() { tm display-message -p -t "$1" '#{window_index}.#{pane_index}'; }

# Pane id of an agent-owned window by name. Status 4: no such window. Status 1: the name is a user's.
find_window() {
    local idx name owned
    while read -r idx name owned; do
        [[ ${name} == "$1" ]] || continue
        [[ -n ${owned} ]] || die "window '$1' exists and was not created by an agent; pick another name"
        tm display-message -p -t "${SESSION}:${idx}.0" '#{pane_id}'
        return 0
    done < <(tm list-windows -t "${SESSION}" -F '#{window_index} #{window_name} #{@agent-window}')
    return 4
}

# ---- the challenge ------------------------------------------------------------

request_key() {
    printf '%s' "$*" | sha256sum | cut -c1-32
}

issue_challenge() {
    local op=$1 name=$2 where=$3 key code now
    key=$(request_key "${SOCKET[*]-}" "${SESSION}" "${op}" "${name}" "${where}")
    code=$(od -An -N3 -tx1 /dev/urandom | tr -d ' \n')
    printf -v now '%(%s)T' -1
    mkdir -p "${CHALLENGE_DIR}" && chmod 700 "${CHALLENGE_DIR}"
    printf '%s %s\n' "${code}" "${now}" >"${CHALLENGE_DIR}/${key}"
    local cmd="${0##*/} ${SOCKET[*]-} ${op} ${name}"
    [[ ${where} != - ]] && cmd+=" ${where}"
    cat >&2 <<EOF
Must you? Nothing was created.

A new ${op} '${name}' is a long-lived pane that someone has to look after. Before you make one:
  - Can tmux-exec.sh run this in the pane you are already in?
  - Is there an idle pane that tmux-list.sh already shows? Reuse it.
  - Does this really need to outlive one command (a REPL, a server, a watcher, a debugger)?

If you still must, repeat the command with the code and a real reason (4+ words):
  ${cmd} --confirm ${code} --reason "<why an existing pane will not do>"
The code works once, for this request only, for ${TTL}s.
EOF
    exit 3
}

# Spend the challenge for this request. Fails unless the code matches and is fresh.
redeem_challenge() {
    local op=$1 name=$2 where=$3 given=$4 key file code ts now
    key=$(request_key "${SOCKET[*]-}" "${SESSION}" "${op}" "${name}" "${where}")
    file="${CHALLENGE_DIR}/${key}"
    [[ -f ${file} ]] || die "no open challenge for this request; run it without --confirm first"
    read -r code ts <"${file}"
    rm -f "${file}"
    printf -v now '%(%s)T' -1
    [[ ${given} == "${code}" ]] || die "wrong code; the challenge is spent, ask again"
    (( now - ts < TTL )) || die "the code expired; ask again"
}

valid_reason() {
    local words
    read -ra words <<<"$1"
    (( ${#words[@]} >= 4 ))
}

# Run the challenge flow for a creating command. Returns when the caller may create.
challenged() {
    local op=$1 name=$2 where=$3 confirm=$4 reason=$5
    if [[ -z ${confirm} ]]; then
        issue_challenge "${op}" "${name}" "${where}"
    fi
    valid_reason "${reason}" || die "--reason must be a real sentence of 4 or more words saying why an existing pane will not do"
    redeem_challenge "${op}" "${name}" "${where}" "${confirm}"
}

# ---- subcommands ----------------------------------------------------------------

cmd_new() {
    local name=${1-} dir=${PWD} confirm="" reason=""
    shift || true
    while (( $# )); do
        case $1 in
            -c) dir=${2-}; shift 2 ;;
            --confirm) confirm=${2-}; shift 2 ;;
            --reason) reason=${2-}; shift 2 ;;
            *) usage ;;
        esac
    done
    check_name "${name}"

    local existing rc=0
    existing=$(find_window "${name}") || rc=$?
    case ${rc} in
        0) target_of "${existing}"; return 0 ;;
        4) ;;
        *) exit "${rc}" ;;
    esac

    challenged new "${name}" "-c ${dir}" "${confirm}" "${reason}"

    local id
    id=$(tm new-window -d -t "${SESSION}:" -n "${name}" -c "${dir}" -P -F '#{pane_id}')
    tm set-option -w -t "${id}" automatic-rename off
    tm set-option -w -t "${id}" @agent-window 1
    tm set-option -p -t "${id}" @agent-owner "${AGENT_PANE}"
    tm set-option -p -t "${id}" @agent-label "${name}"
    target_of "${id}"
}

cmd_split() {
    local name=${1-} dir_flag=-v size="" where="" confirm="" reason=""
    shift || true
    while (( $# )); do
        case $1 in
            -h) dir_flag=-h; shift ;;
            -l) size=${2-}; shift 2 ;;
            -t) where=${2-}; shift 2 ;;
            --confirm) confirm=${2-}; shift 2 ;;
            --reason) reason=${2-}; shift 2 ;;
            *) usage ;;
        esac
    done
    check_name "${name}"

    local anchor
    if [[ -n ${where} ]]; then
        anchor=$(resolve "${where}") || die "no such target: ${where}"
        local win_owned=0 here agent_win
        window_owned "${anchor}" && win_owned=1
        here=$(tm display-message -p -t "${anchor}" '#{window_id}')
        agent_win=$(tm display-message -p -t "${AGENT_PANE}" '#{window_id}')
        (( win_owned )) || [[ ${here} == "${agent_win}" ]] || die "window ${where} was not created by an agent; refusing to split it"
    else
        anchor=${AGENT_PANE}
    fi

    local win_id existing pid label
    win_id=$(tm display-message -p -t "${anchor}" '#{window_id}')
    while read -r pid label; do
        if [[ ${label} == "${name}" ]]; then
            target_of "${pid}"
            return 0
        fi
    done < <(tm list-panes -t "${win_id}" -F '#{pane_id} #{@agent-label}')

    challenged split "${name}" "${dir_flag} ${size:--} ${where:--}" "${confirm}" "${reason}"

    local args=(split-window -d "${dir_flag}" -t "${anchor}" -P -F '#{pane_id}')
    [[ -n ${size} ]] && args+=(-l "${size}")
    local id
    id=$(tm "${args[@]}")
    tm select-pane -t "${id}" -T "${name}"
    tm set-option -p -t "${id}" @agent-owner "${AGENT_PANE}"
    tm set-option -p -t "${id}" @agent-label "${name}"
    target_of "${id}"
}

cmd_ls() {
    local pid label
    while read -r pid label; do
        [[ -n ${label} ]] || continue
        printf '%s %s\n' "$(target_of "${pid}")" "${label}"
    done < <(tm list-panes -s -t "${SESSION}" -F '#{pane_id} #{@agent-label}')
}

cmd_rename() {
    local target=${1-} name=${2-} id
    check_name "${name}"
    id=$(resolve "${target}") || die "no such target: ${target}"
    window_owned "${id}" || die "window of ${target} was not created by an agent; refusing to rename it"
    tm rename-window -t "${id}" "${name}"
    tm set-option -p -t "${id}" @agent-label "${name}"
}

cmd_close() {
    local target=${1-} id
    [[ -n ${target} ]] || usage
    id=$(resolve "${target}") || die "no such target: ${target}"
    [[ ${id} != "${AGENT_PANE}" ]] || die "refusing to close the agent's own pane"
    pane_owned "${id}" || die "${target} was not created by an agent; refusing to close it"
    tm kill-pane -t "${id}"
}

case ${SUB} in
    new) cmd_new "$@" ;;
    split) cmd_split "$@" ;;
    ls) cmd_ls ;;
    rename) cmd_rename "$@" ;;
    close) cmd_close "$@" ;;
esac
