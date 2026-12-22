# ansible-kubernetes-ops-redhat-openshift

Ansible automation for the life cycle of self-managed Red Hat OpenShift clusters: Agent-based installation, health checks, etcd backups and controlled updates.

## Playbooks

| Playbook | What it does | Changes the cluster |
|---|---|---|
| `playbooks/create-iso.yml` | Checks the inputs and DNS, then builds the Agent-based Installer ISO | No |
| `playbooks/wait-install.yml` | Waits for the installation to finish | No |
| `playbooks/healthcheck.yml` | Checks operators, nodes, machine config pools and pending certificates | No |
| `playbooks/etcd-backup.yml` | Takes an etcd backup, copies it off the cluster and verifies it | Temporary files on one node |
| `playbooks/upgrade.yml` | Health check, etcd backup, update, then another health check | Yes |

## Design

OpenShift nodes run Red Hat Enterprise Linux CoreOS and are managed by cluster Operators. This project therefore does not log in to nodes or install packages on them. Everything runs on the control node through the supported tools, `openshift-install` and `oc`.

```text
control node (Ansible, oc, openshift-install)
     |-- agent ISO ------> hosts boot once and install themselves
     |-- OpenShift API --> health, backup, updates
```

## Requirements

- Linux control node with ansible-core 2.15 or later
- An OpenShift subscription or evaluation, and a pull secret from the Red Hat Hybrid Cloud Console
- `oc` and `openshift-install` in the `PATH`. **The version of `openshift-install` decides the OpenShift version you install.**
- `nmstatectl`: `sudo dnf install /usr/bin/nmstatectl`
- Hosts that meet the minimum sizes in the Red Hat documentation for your version

DNS records:

| Record | `baremetal` platform | `none` platform |
|---|---|---|
| `api.<cluster>.<domain>` | API virtual IP | Load balancer (or the single node) |
| `api-int.<cluster>.<domain>` | Not needed | Load balancer (or the single node) |
| `*.apps.<cluster>.<domain>` | Ingress virtual IP | Load balancer (or the single node) |

Use `baremetal` for three control plane nodes when OpenShift should manage the virtual IPs itself. Use `none` for single-node clusters or when you provide the load balancer.

## Install a cluster

> **Warning:** booting a host from the ISO erases its installation disk. Check `mac` and `root_device` for every host.

```bash
cp inventory/example.yml inventory/hosts.yml   # ignored by Git
# edit inventory/hosts.yml, then:

ansible-playbook -i inventory/hosts.yml playbooks/create-iso.yml
```

Boot every host from `agent.x86_64.iso` in `ocp_install_dir`, then run:

```bash
ansible-playbook -i inventory/hosts.yml playbooks/wait-install.yml
ansible-playbook -i inventory/hosts.yml playbooks/healthcheck.yml
```

The installer uses short-lived certificates, so boot the hosts soon after you create the ISO. To build a new ISO, use a new, empty `ocp_install_dir`.

The installation directory holds the admin kubeconfig, the `kubeadmin` password and the ISO, which contains your pull secret. It is created with mode `0700`. Configure an identity provider and remove the `kubeadmin` user once another cluster administrator works.

## Use an existing cluster

The health check, backup and update playbooks work with any self-managed cluster. Set `ocp_kubeconfig` to a kubeconfig with `cluster-admin` rights.

## etcd backup

```bash
ansible-playbook -i inventory/hosts.yml playbooks/etcd-backup.yml
```

The role runs Red Hat's `cluster-backup.sh` on one control plane node, copies both files to `etcd_backup_dir`, compares SHA-256 checksums, and only then removes the copy on the node.

Both files are needed for a restore, and both are sensitive. If etcd encryption is enabled, the `static_kuberesources` archive contains the encryption keys, so store it separately from the snapshot. Follow the Red Hat restore procedure for your version.

## Update

```bash
ansible-playbook -i inventory/hosts.yml playbooks/upgrade.yml \
  -e ocp_target_version=5.0.6 -e ocp_channel=stable-5.0
```

The playbook stops before changing anything if:

- the cluster is not healthy
- the target is not in the list of recommended updates
- the cluster reports `Upgradeable=False` and the target is a new minor or major release
- a machine config pool or a machine health check needs attention

It never uses `--force` and never accepts administrator acknowledgements for you. If it times out, the update continues in the cluster; run the same command again to keep watching.

## Main variables

| Variable | Purpose |
|---|---|
| `ocp_install_dir` | Private directory for installer files |
| `ocp_kubeconfig` | Kubeconfig used by the day-2 playbooks |
| `ocp_cluster_name`, `ocp_base_domain` | Cluster DNS name |
| `ocp_platform` | `baremetal` or `none` |
| `ocp_api_vip`, `ocp_ingress_vip` | Virtual IPs for `baremetal` |
| `ocp_machine_network` | Network that contains the hosts |
| `ocp_hosts` | Host names, roles, MAC and IP addresses, and disks |
| `ocp_target_version`, `ocp_channel` | Update target, and an optional channel change |
| `etcd_backup_dir` | Local backup directory |

## Limits

- x86_64 clusters with one or three control plane nodes, IPv4 and one static NIC per host
- Connected installations only, with no mirror registry or proxy settings
- Machine health checks must be paused by an administrator before an update

## License

MIT. This is an independent project and is not affiliated with or supported by Red Hat.
