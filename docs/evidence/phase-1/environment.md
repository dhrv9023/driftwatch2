# Phase 1 environment fingerprint: home laptop

- **Captured:** 2026-12-20, read-only, **before** uv and Python 3.14.11 were installed for step B1.
- **Machine:** `home` (hardware identity matches docs/DEVELOPMENT_ENVIRONMENT.md section 3).
- **Command set:** docs/DEVELOPMENT_ENVIRONMENT.md section 5, plus `py list`.
- **Redaction:** the user profile path, host name and user name are replaced if they occur.

## Differences from the documented state (section 3 and BASELINE_REPORT.md sections 8.2 and 8.3)

| Item | Documented (2026-12-18) | Now |
|---|---|---|
| Docker, Compose | 29.10.1 / v5.8.1 | not found |
| Ollama, `qwen2.5:3b` | 0.40.19, one model | `ollama` not found (models not checked further) |
| WSL | installed, default v2 | `wsl --status` fails: `REGDB_E_CLASSNOTREG` |
| Supabase containers | present | cannot be checked without Docker (the owner reports them gone) |
| Python | 3.12.10 | 3.15.3 (default) and 3.12.10 |
| Node / npm | v24.21.0 / 11.19.0 | both found; versions NOT RUN (`node --version` is not in the section 5 command set) |
| NVIDIA driver | 621.24 | 621.47 |
| Git | 2.56.1.windows.1 | 2.56.1.windows.2 |
| Free disk | C: 25.6 GiB, E: 13.0 GiB | much larger (bytes in the output below) |

Phase 1 needs none of the missing tools. Docker and WSL must be repaired before Phase 2, Ollama before Phase 3.

## Change made outside the repository in step B1

One entry was added to the **user** PATH (not the machine PATH), accepted by the owner on 2026-12-20:

```text
%USERPROFILE%\.local\bin
```

This PowerShell command removes it (NOT RUN; open a new terminal afterwards). It leaves every other entry in place:

```powershell
$entry = "$env:USERPROFILE\.local\bin"
$kept = [Environment]::GetEnvironmentVariable('Path', 'User') -split ';' | Where-Object { $_ -ne $entry }
[Environment]::SetEnvironmentVariable('Path', ($kept -join ';'), 'User')
```

## Real output

Probes run with the project .venv removed from PATH and VIRTUAL_ENV unset.

```text
PS> Get-CimInstance Win32_OperatingSystem | Select Caption,Version,BuildNumber,OSArchitecture | Format-List


Caption        : Microsoft Windows 11 Home Single Language
Version        : 10.0.26300
BuildNumber    : 26300
OSArchitecture : 64-bit
```

```text
PS> Get-CimInstance Win32_Processor | Select Name,NumberOfCores,NumberOfLogicalProcessors | Format-List


Name                      : AMD Ryzen 5 8645HS w/ Radeon 760M Graphics
NumberOfCores             : 6
NumberOfLogicalProcessors : 12
```

```text
PS> Get-CimInstance Win32_VideoController | Select Name,AdapterRAM,DriverVersion | Format-List


Name          : AMD Radeon(TM) Graphics
AdapterRAM    : 536870912
DriverVersion : 32.0.32031.5009

Name          : NVIDIA GeForce RTX 2050
AdapterRAM    : 4293918720
DriverVersion : 32.0.16.2147
```

```text
PS> $o = Get-CimInstance Win32_OperatingSystem; "{0:N1} GB total, {1:N1} GB free" -f ($o.TotalVisibleMemorySize/1MB),($o.FreePhysicalMemory/1MB)
15.2 GB total, 4.4 GB free
```

```text
PS> Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3" | Select DeviceID,Size,FreeSpace | Format-Table -AutoSize

DeviceID         Size    FreeSpace
--------         ----    ---------
C:       327693627392 211879976960
E:       182031396864  46950584320
Z:         1028399104   1002868736
```

```text
PS> foreach($c in 'git','python','uv','node','npm','docker','psql','redis-cli','ollama','nvidia-smi','wsl','gh'){ "$c : " + [bool](Get-Command $c -ErrorAction SilentlyContinue) }
git : True
python : True
uv : False
node : True
npm : True
docker : False
psql : False
redis-cli : False
ollama : False
nvidia-smi : True
wsl : True
gh : False
```

```text
PS> git --version
git version 2.56.1.windows.2
```

```text
PS> python --version
Python 3.15.3
```

```text
PS> py list
Tag           Name            Managed By  Version  Alias
3.15[-64]  *  Python 3.15.3   PythonCore  3.15.3   python3[-64].exe, python3.15[-64].exe
3.12[-64]     Python 3.12.10  PythonCore  3.12.10  python3.12[-64].exe
```

```text
PS> docker --version
ERROR: The term 'docker' is not recognized as the name of a cmdlet, function, script file, or operable program. Check the spelling of the name, or if a path was included, verify that the path is correct and try again.
```

```text
PS> docker compose version
ERROR: The term 'docker' is not recognized as the name of a cmdlet, function, script file, or operable program. Check the spelling of the name, or if a path was included, verify that the path is correct and try again.
```

```text
PS> ollama --version
ERROR: The term 'ollama' is not recognized as the name of a cmdlet, function, script file, or operable program. Check the spelling of the name, or if a path was included, verify that the path is correct and try again.
```

```text
PS> ollama list
ERROR: The term 'ollama' is not recognized as the name of a cmdlet, function, script file, or operable program. Check the spelling of the name, or if a path was included, verify that the path is correct and try again.
```

```text
PS> nvidia-smi
Sun Dec 20 16:52:59 2026
+-----------------------------------------------------------------------------------------+
| NVIDIA-SMI 621.47                 KMD Version: 621.47        CUDA UMD Version: 13.5     |
+-----------------------------------------+------------------------+----------------------+
| GPU  Name                  Driver-Model | Bus-Id          Disp.A | Volatile Uncorr. ECC |
| Fan  Temp   Perf          Pwr:Usage/Cap |           Memory-Usage | GPU-Util  Compute M. |
|                                         |                        |               MIG M. |
|=========================================+========================+======================|
|   0  NVIDIA GeForce RTX 2050      WDDM  |   00000000:01:00.0 Off |                  N/A |
| N/A   53C    P0              7W /   50W |       0MiB /   4096MiB |      0%      Default |
|                                         |                        |                  N/A |
+-----------------------------------------+------------------------+----------------------+

+-----------------------------------------------------------------------------------------+
| Processes:                                                                              |
|  GPU   GI   CI              PID   Type   Process name                        GPU Memory |
|        ID   ID                                                               Usage      |
|=========================================================================================|
|  No running processes found                                                             |
+-----------------------------------------------------------------------------------------+
```

```text
PS> wsl --status
Class not registered

Error code: Wsl/CallMsi/Install/REGDB_E_CLASSNOTREG
```
