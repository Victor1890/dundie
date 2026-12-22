#!/usr/bin/env bash
# Source this file, then call: load_env_file <path>
# Reads KEY=VALUE lines (optional "export ", optional quotes, # comments) into the environment.
# A variable that is already set wins over the file. Nothing in the file is executed.
# Runs under /bin/bash 3.2.

load_env_file() {
    local file=$1 line key val
    [[ -f "$file" ]] || return 0
    while IFS= read -r line || [[ -n "$line" ]]; do
        line="${line%$'\r'}"
        line="${line#"${line%%[![:space:]]*}"}"
        [[ -z "$line" || "$line" == \#* ]] && continue
        line="${line#export }"
        [[ "$line" == *=* ]] || continue
        key="${line%%=*}"
        val="${line#*=}"
        key="${key%"${key##*[![:space:]]}"}"
        [[ "$key" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || continue
        val="${val#"${val%%[![:space:]]*}"}"
        if [[ ${#val} -ge 2 && ( "$val" == \"*\" || "$val" == \'*\' ) ]]; then
            val="${val:1:${#val}-2}"
        else
            val="${val%%[[:space:]]#*}"
            val="${val%"${val##*[![:space:]]}"}"
        fi
        [[ -n "${!key+x}" ]] || export "$key=$val"
    done <"$file"
}
