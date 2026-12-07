# cmx vm console

## Overview

The `cmx vm console` command provides an interactive console view of a virtual
machine. By default it streams the VM's serial **text** console directly to the
terminal, but it can also open a graphical console via **noVNC** or **Spice**.

### Features

- **Text console** – Simple terminal output, suitable for most debugging tasks.
- **Graphical consoles** – Use `--type novnc` or `--type spice` to obtain a URL
  that opens a browser‑based graphical console.
- **Follow mode** – With `--follow` the command polls for new console output
  (similar to `tail -f`). This is useful for long‑running processes where you
  want to watch live output.

## Options

| Option | Description |
|--------|-------------|
| `NAME` (positional) | The name of the VM to connect to. If omitted the command uses the
  last‑used VM from the context. |
| `-t, --type <text|novnc|spice>` | Choose the console type. `text` streams output to the
  terminal, `novnc` opens a noVNC graphical console, and `spice` opens a Spice
  graphical console. Default: `text`. |
| `-f, --follow` | When using the `text` console, keep polling for new output
  (behaves like `tail -f`). |

## Usage

```bash
cmx vm console [NAME] [--type text|novnc|spice] [--follow]
```

## Examples

### Text console (default)

```bash
# Show the serial console output of a VM named "my‑vm"
cmx vm console my-vm
```

### Follow mode

```bash
# Continuously follow the console output (Ctrl‑C to stop)
cmx vm console my-vm --follow
```

### Graphical console (noVNC)

```bash
# Open a noVNC console in the default web browser
cmx vm console my-vm --type novnc
```

### Graphical console (Spice)

```bash
# Open a Spice console in the default web browser
cmx vm console my-vm --type spice
```

If the selected console type is not supported by the active provider, the CLI
falls back to an SSH session and prints a warning.

---

For more detailed information on VM management, see the [CLI Reference]
(../cli.md) and the [Architecture Overview](../architecture.md).
