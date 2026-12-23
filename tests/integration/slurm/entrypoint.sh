#!/usr/bin/env bash
set -euo pipefail

: "${SSH_AUTHORIZED_KEY:?SSH_AUTHORIZED_KEY environment variable must be set}"

install -d -m 700 -o slurmtest -g slurmtest /home/slurmtest/.ssh
printf '%s\n' "${SSH_AUTHORIZED_KEY}" > /home/slurmtest/.ssh/authorized_keys
chown slurmtest:slurmtest /home/slurmtest/.ssh/authorized_keys
chmod 600 /home/slurmtest/.ssh/authorized_keys

HOSTNAME_SHORT="$(hostname -s)"
sed "s/__HOSTNAME__/${HOSTNAME_SHORT}/g" /etc/slurm/slurm.conf.template > /etc/slurm/slurm.conf
chown slurm:slurm /etc/slurm/slurm.conf
chmod 644 /etc/slurm/slurm.conf

install -d -m 755 -o munge -g munge /run/munge
su -s /bin/bash munge -c "/usr/sbin/munged"

/usr/sbin/slurmctld
/usr/sbin/slurmd

exec /usr/sbin/sshd -D -e
