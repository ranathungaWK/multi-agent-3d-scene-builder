# Security

The main danger is code written by an AI model. It is treated as hostile, and everything it returns as well.

## The sandbox

AI-written code reaches a separate process through standard input and returns only an STL file through standard output.

| Limit | Linux (bubblewrap) | macOS and Windows (Docker) |
|---|---|---|
| Network | No network inside the box | `--network none` |
| Files | Only system libraries and Python packages, read-only. No home folder | Only the image, read-only |
| Writing | One temporary folder in memory, deleted afterwards | The same |
| Secrets | The box starts with an empty environment | The same |
| Other programs | A system-call filter blocks starting programs and opening sockets | The same |
| Time, memory, file size | Limited, then stopped by force | The same |

Before each run, `safety_probes.py` attacks the box itself: it tries to reach the network, to read a planted secret and
to write outside. If one attack works, or if no sandbox exists, the program stops. There is no "run anyway" option.

**A mistake this prevented:** starting bubblewrap with `--clearenv` looked safe, but the API key could still be read
through `/proc/1/environ`, because the bubblewrap process itself had received it. Bubblewrap now starts with an empty
environment, and a test searches for a planted key in every place we know.

## Threats, controls and proof

| Threat | Control | Proof |
|---|---|---|
| Code steals the API key | Empty environment, no home folder | `test_key_cannot_be_read` |
| Code reads or changes files | Read-only system, temporary folder in memory | `test_host_files_are_absent`, `test_nothing_outside_the_job_folder_is_writable` |
| Code uses the internet | No network, sockets blocked | `test_network_is_absent` |
| Endless loop, memory, disk or process bomb | One limit for each | `test_endless_loop_is_stopped` and three more |
| Broken or missing sandbox | Probes first, otherwise stop | `test_a_leaking_sandbox_is_refused`, `test_no_sandbox_means_no_execution` |
| Hostile output file | Size limit, only plain binary STL, links refused | `test_hostile_stl_files_are_refused` |
| Hidden instructions in a prompt | Prompts are marked as data. Agents have no shell, no web access and no secrets | `test_hostile_text_is_shown_but_never_active` |
| Script inside a prompt runs in the report | All text is escaped, and the page may not load anything | The same test |
| A name leaves the run folder | Strict names and path checks | `test_unsafe_names_are_refused`, `test_paths_cannot_leave_the_folder` |
| Key in logs or Git | Every log line is filtered, `.env` is ignored, CI searches the history | `test_keys_are_removed_everywhere` |
| Runaway spending | The worst-case price is reserved before each call. A limit on the key itself is a second barrier | `test_cost_limit_is_checked_before_sending` |
| A closed model is used | Fixed list, and the model named in the reply is compared | `test_other_models_are_refused`, `test_a_swapped_model_is_noticed` |
| Unsafe dependency | Lock file with hashes, pinned CI actions, `pip-audit` | CI |

## What remains

- A flaw in the Linux kernel, bubblewrap or Docker could let code escape. For a public service, a virtual machine for
  each job would be the next step.
- Prompts are sent to OpenRouter. Only providers that keep no data are allowed, but do not type secrets into a prompt.
- `CVE-2026-137940` in Pillow has no fixed version yet. It needs TIFF files and the ImageMath module. This program opens
  no image files and does not use that module, so CI ignores this one entry.
