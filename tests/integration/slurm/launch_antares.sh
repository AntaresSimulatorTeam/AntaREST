#!/usr/bin/env bash
#SBATCH --output=antares-out-%j.txt
#SBATCH --error=antares-err-%j.txt
set -euo pipefail

INPUT_ZIP="$1"
VERSION="$2"
JOB_TYPE="$3"
POST_PROCESSING="$4"
OTHER_OPTIONS="${5:-}"

if [[ "${JOB_TYPE}" != "ANTARES" ]]; then
    echo "Unsupported job type: ${JOB_TYPE}" >&2
    exit 1
fi

SOLVER_DIR="/opt/antares/${VERSION}"
SOLVER_BIN="${SOLVER_DIR}/antares-solver"
if [[ ! -x "${SOLVER_BIN}" ]]; then
    echo "Antares solver binary not found for version ${VERSION}: ${SOLVER_BIN}" >&2
    exit 1
fi

WORKDIR="$(mktemp -d)"
trap 'rm -rf "${WORKDIR}"' EXIT

unzip -q "${SLURM_SUBMIT_DIR}/${INPUT_ZIP}" -d "${WORKDIR}"
STUDY_DIR="${WORKDIR}/${SLURM_JOB_NAME}"

SOLVER_ARGS=("--force-parallel" "${SLURM_CPUS_PER_TASK:-1}")
if [[ -n "${OTHER_OPTIONS}" ]]; then
    read -r -a TOKENS <<< "${OTHER_OPTIONS}"
    for token in "${TOKENS[@]}"; do
        case "${token}" in
            coin|sirius)
                SOLVER_ARGS+=("--linear-solver" "${token}")
                ;;
            solver-logs)
                SOLVER_ARGS+=("--solver-logs")
                ;;
            export-mps)
                SOLVER_ARGS+=("--named-mps-problems")
                ;;
        esac
    done
fi

SOLVER_EXIT_CODE=0
LD_LIBRARY_PATH="${SOLVER_DIR}${LD_LIBRARY_PATH:+:${LD_LIBRARY_PATH}}" \
    "${SOLVER_BIN}" "${SOLVER_ARGS[@]}" "${STUDY_DIR}" || SOLVER_EXIT_CODE=$?

if [[ -d "${STUDY_DIR}/output" ]] && [[ -n "$(ls -A "${STUDY_DIR}/output")" ]]; then
    (
        cd "${WORKDIR}"
        zip -qr "${SLURM_SUBMIT_DIR}/finished_${SLURM_JOB_NAME}_${SLURM_JOB_ID}.zip" "${SLURM_JOB_NAME}/output"
    )
fi

exit "${SOLVER_EXIT_CODE}"
