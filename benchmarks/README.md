# Copy Trading benchmarks

**Tasks:** ZeroShot’s model/harness runs and published ranking are below; [Modeling entries and results](copy_trading_modeling/README.md) are separate. Both have [local Harbor entry points](../tasks/_harbor/README.md).

## Official ranking

The [leaderboard](https://realtaki.github.io/memebench/#current-ranking) compares
matched 200-case runs. New submissions use the [launch-identity release](../tasks/copy_trading_zeroshot/README.md#release-check).
The previous V8 Luna comparison, [archived pilot](#batch01-archive) and
500-case extension are separate cohorts or evidence protocols.

## Reproduce a published run

The `code_commit` in each scorecard is the original execution revision.
A Git author correction changed commit IDs but not the source trees. To
check out those exact revisions, run the block below from a current full
clone. It creates an independent directory without modifying your checkout
or calling a model.

<details>
<summary>Restore the public snapshots and verify their original hashes</summary>

Each line maps **original commit → current commit → original parent**.
The command copies only the public trees and restores the parent line in
each commit. It checks the resulting ID before checkout. The snapshots are
shallow, not a replacement for the repository history.

```sh
(
  set -eu
  dst=$(mktemp -d)
  git init -q "$dst"
  while read -r old current parent; do
    restored=$(git cat-file commit "$current" |
      sed "2s/^parent .*/parent $parent/" |
      git -C "$dst" hash-object -w -t commit --stdin)
    test "$restored" = "$old"
    echo "$old" >> "$dst/.git/shallow"
    git rev-parse "$current^{tree}" >> "$dst/.git/trees"
  done <<'PINS'
0697d531501f03e389ae3480fc5007df0a654d81 1e4afcc62c18f4ea00a23cedb4adfb007674eeac ae3d34d605abb7670892b7e07f5390051ebbf9ed
077cc43273d842373c1b977b5d48dfd864adcfef f92bce71547b25f11dff367e5d559f39eb6587b9 df0f5946c5d4ac0b740cd1f11cfb3b3f7b21b953
186d27e3bc275e5b6004fda5de92e638f674ed56 d0d4e471a1f9886ee69e7c6fc8d78ea085422d8a 035494a30cf1efe6b4dc20ae8b2f7f421efe86a8
254d84b086ede29d741b97cef599230d58b0b24d a47860b5bed0c6cc426abfba701fae2ff496ffd9 8cf08a32ed03456dd8d8264697e7876e20f6141a
347f93044ab69fb06123f1b8f361a8901429fd77 f8692bf8e3f25df537a8acaa9f2f875f57a341bc f23da6059e37745db70b4cd8e422c498b9510b0c
3a3331cdd6f8e1656dec9e2d705516946a365242 a8c2493233be0ed94e2d945d190497fa89548243 d56e7dc421192bf3d2e58dba460514f884c7054c
40255ee4a314c965bde5016be90c3dfdb810b785 32e2f528cf5e1870feeb9dd33bb709972222d53c 4f776b72a654e05b591265f89df5df573be59e1e
4b666287f3ee53ca7dab74587279a34d1996ffbc 4224d2d439addc343c741811dc66b66ec4946a32 cf0d971f1b70df81377b2df4cf27da2d2f7479e2
7ec2f5702fad150a201544bde857cb0e407f06b4 7e7a7d83fce6d669525d674cbcbd8442e4d3ab3e bcaecacafc2453e4f2c32a58915d4f555584a20b
8249788b0eabc3c728b830a2d257bf9182a7f62e 5e5cb8e48916197f611c4629fa932b0710de0a95 644bb8a12c24707831592708e77d505417fe8570
8ad4657328f011cd0a9910666dae47babd1a6c9e 51da22110843c40bdd657cf18c47b725898cee19 f0235c26a9ad95cc156595dd45bea64984cf609d
918a4e560ca61cfc9e05fdcf798a7d0af1e6913e f5d6dea152d2c999456b18e6b2543229b0008549 0e15f87123e20b0bee84a9378538f5f2e7c94ec2
c512e66f9df64874afd84dea1fd128a69c8680dd 2d1c788a9db628257b6aeef242f0ae7fd57cb60d 40255ee4a314c965bde5016be90c3dfdb810b785
cb34f593719fd6e2aa91265a8f89a97aed941055 fa6e484158f125f67f732c7c89eba3aab4d594d1 7f96b7c3bc1a2c3e0ce5299fc9301773e5d0b620
d73c187c5fdc1df6af82c47dc811229f5da5c779 0738719d1505c8d3e9ce2d5a2d74b402fa43a4d3 f6eabbafbfa7bd5e9c0998c53715b68aa38d1072
f0235c26a9ad95cc156595dd45bea64984cf609d aadd47fcd342e34aa321877e2a5beee9ff14bcdb 7ec2f5702fad150a201544bde857cb0e407f06b4
PINS
  git pack-objects --stdout --revs < "$dst/.git/trees" |
    git -C "$dst" index-pack --stdin >/dev/null
  git -C "$dst" checkout -q --detach 40255ee4a314c965bde5016be90c3dfdb810b785
  echo "Step-5 Simple snapshot: $dst"
)
```

In the printed directory, run `git checkout --detach <code_commit>` for
another scorecard. This recipe covers the public revisions referenced
by the published results. The Sol recovery runs also used temporary
instrumentation revisions that were never on public main. See the
[Codex source recovery recipe](copy_trading_zeroshot/codex-sdk+GPT-6.2-Sol-Medium/v9-paper-seed42-200/report.md#reconstruct-the-exact-recovery-source)
and each run’s `provenance.json`.

</details>


## Run a configuration
Current verified entries use [native Harbor](../tasks/_harbor/README.md) only. The four GPT Medium model profiles (Luna, Terra, Sol, Astra) each have Simple, Pi and Codex SDK entries for both ZeroShot and Modeling, 24 native configurations. Profiles use the same checked task entry, not copied historical runners. The benchmark starts the real model/Harness inside the disposable Agent container, using the declared native runtime login. No custom provider proxy or old standalone runner.

```sh
arm=benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium
"$arm/run.sh" --shared /path/to/shared --examples /path/to/examples --seed 42 --size 200 --dry-run
"$arm/run.sh" --shared /path/to/shared --examples /path/to/examples --seed 42 --size 200
```

See Harbor documentation for resource, prompt and timing conditions, private run evidence and resume. The dry run makes no model request. Provider login, live quota and actual execution must be checked separately. The current native profiles use the existing ChatGPT subscription route. GPT-6.3 Astra is available in the account catalog at 272,000 tokens; the older pinned Pi SDK provides its Codex Responses transport descriptor, but the actual outgoing model ID remains gpt-6.3-astra. Native Pi/Codex defaults are preserved. A no-model dry run does not establish live model access or quota.

Historical Step-5, AGY and other non-Harbor configurations retain their scores and source/provenance pins, without obsolete launch code. Step-5 is not a current native entry: Step Plan documents Chat Completions and Messages ([official subscription documentation](https://platform.stepfun.com/docs/zh/step-plan/overview)), while the existing native GPT adapters use Codex Responses. A verified subscription route and compatible native adapter are needed before admitting an arm; no paid API or proxy substitution. The removed legacy executables remain in [Git history at c7d3fc8](https://github.com/realTaki/memebench/tree/c7d3fc899e70eadd0dfff3911b4e5439c02be3d9); use **each result's original pinned execution revision**, not the current native runtime, for exact historical reproduction. No new legacy run or comparison is admitted.

## Batch01 archive

These four reports used an earlier MCP toolset. The frozen
[protocol notes](https://github.com/realTaki/memebench/blob/f8692bf8e3f25df537a8acaa9f2f875f57a341bc/benchmarks/README.md)
describe the original roster and scoring. A new seeded run uses a different cohort.

- [Codex · Luna](https://github.com/realTaki/memebench/blob/f8692bf8e3f25df537a8acaa9f2f875f57a341bc/benchmarks/copy_trading/codex-sdk%2BGPT-6-Luna-Medium/result.json)
- [Pi · Luna](https://github.com/realTaki/memebench/blob/f8692bf8e3f25df537a8acaa9f2f875f57a341bc/benchmarks/copy_trading/pi-agent-session%2BGPT-6-Luna-Medium/result.json)
- [Simple · Luna](https://github.com/realTaki/memebench/blob/f8692bf8e3f25df537a8acaa9f2f875f57a341bc/benchmarks/copy_trading/simple-agent%2BGPT-6-Luna-Medium/result.json)
- [Simple · Sol](https://github.com/realTaki/memebench/blob/f8692bf8e3f25df537a8acaa9f2f875f57a341bc/benchmarks/copy_trading/simple-agent%2BGPT-6.2-Sol-Medium/result.json)
