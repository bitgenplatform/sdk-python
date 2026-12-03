# Connectors

A connector — a *core* — is a service the BITGEN platform is plugged into: a bank (`RAMP`), an exchange (`TRADING`), a custodian (`CUSTODY`), a staking provider (`STAKING`), an identity verification service (`IDENTITY`) or an anti-money-laundering service (`AML`). `client.core` reads this catalogue: which connectors exist, their state, and — for staking providers — the asset and the offer they carry ([Staking](staking.md)). It also reads which connectors an organization uses and their configuration, and changes them.

Examples use `client`, a `BitgenClient` configured with a login and a password ([Configuration](../configuration.md#session)): changing a configuration needs a session, the other methods take an API key too.

## Methods

| Method | What it does | Returns |
|---|---|---|
| `list(...)` | Lists the connectors of the platform, optionally filtered by type, asset and state | `Page[Core]` |
| `get(core)` | Reads one connector | `Core` |
| `config(organization)` | Reads the connectors an organization uses, and their configuration | `dict[str, CoreSetting]` |
| `configure(settings, organization)` | Changes them | `None` |

Models of this resource, under `bitgen.models`: `Core`, `CoreConfigField`, `CoreConfigData`, `CoreSetting`, `CoreSettingField`, `AssetRef`, `OrganizationRef` — and the constant classes `CoreType`, `CoreState`.

The catalogue is managed by BITGEN. The organization a configuration belongs to is the one given — the scope of the client when none is: a signed-in user reads and changes the organizations where their role carries the right to, an API key reads its own only.

## List

```
client.core.list(*, type: str | None = None, asset: str | models.Asset | AssetRef | None = None, state: str | None = None) -> Page[Core]
```

Not paginated: `count` is everything that matches. All the filters are optional and combine.

| Argument | Type | Description |
|---|---|---|
| `type` | `str \| None` | `CoreType.IDENTITY`, `AML`, `TRADING`, `CUSTODY`, `STAKING` or `RAMP` — anything else is refused before any request |
| `asset` | `str \| models.Asset \| AssetRef \| None` | Only the connectors attached to this asset (the `STAKING` ones), by uuid, ISO code or model ([Assets](../concepts.md#assets)) — unknown → `404 unknown_asset` |
| `state` | `str \| None` | `CoreState.ENABLED` or `CoreState.DISABLED` — anything else is refused before any request |

```python
from bitgen import Asset
from bitgen.models import CoreType

banks = client.core.list(type=CoreType.RAMP)
exchanges = client.core.list(type=CoreType.TRADING)
custodians = client.core.list(type=CoreType.CUSTODY)
providers = client.core.list(type=CoreType.STAKING, asset=Asset.ETH)  # the staking providers of ETH

for provider in providers.items:
    print(provider.name, provider.asset.iso if provider.asset else None, provider.state)  # bitgen_eth ETH ENABLED
```

Returns the matching `Core` connectors ([get](#get)).

## Get

```
client.core.get(core: str | Core) -> Core
```

`core` is the uuid of the connector, or a `Core`.

```python
core = client.core.get("CORE_UUID")

for field in core.config:
    print(field.name, field.data.value)  # min_deposit 1 …
```

Returns a `Core`:

| Property | Description |
|---|---|
| `uuid` | The connector |
| `state` | `CoreState.ENABLED` or `CoreState.DISABLED` — a string |
| `name` | The identifier of the connector — for a `STAKING` connector, `<provider>_<iso>` (`figment_sol`, `bitgen_eth`) |
| `label` | Display name |
| `type` | `CoreType.IDENTITY`, `AML`, `TRADING`, `CUSTODY`, `STAKING` or `RAMP` — a string |
| `asset` | `AssetRef` (`uuid`, `iso`, `label`) for a `STAKING` connector (derived from its `name`), `None` for the other types |
| `config` | The configuration schema of the connector, a list of `CoreConfigField`: `name` (key), `label` (display names by language, `{"fr": …, "en": …}`), `data` (`CoreConfigData`: `type` — `string`, `int`, `bool`, `password` or `webhook` — and `value`, the value, empty for secrets). The secrets of your organization's configuration never appear here. |

An unknown uuid answers `404 unknown_core`.

## Config

```
client.core.config(organization: OrganizationRef | None = None) -> dict[str, CoreSetting]
```

The connectors an organization uses, by type (`CoreType`): a `CoreSetting` per type it configured — `enabled`, `provider` (the `name` of a connector of the catalogue, `None` for `STAKING`, whose providers go by asset) and `config`, the fields of the connector with the values of the organization. **The `password` fields are read as `***`**, never in clear. An organization that never configured anything answers `{}`.

```python
from bitgen.models import CoreType

custody = client.core.config().get(CoreType.CUSTODY)

if custody:
    print(custody.provider)  # fireblocks
    for field in custody.config:
        print(field.name, field.data.type)  # apiKey password …
```

A field of type `webhook` carries the address where the provider sends its notifications: the one to give the provider.

## Configure

```
client.core.configure(settings: Mapping[str, Mapping[str, Any]], organization: OrganizationRef | None = None) -> None
```

Changes the connectors of an organization, **type by type: the types left out are kept as they are**, and `"enabled": False` takes a type off. An enabled type names its `provider` — a connector of the catalogue of this type — and sends **every field** of that connector by `name`, no more, no less (`400 invalid_core_config_schema`); `STAKING` takes `{"enabled": True, "provider": None, "config": []}` — its providers go by asset. The simplest way is to read the configuration, change what has to change, and send it back:

```python
from bitgen.models import CoreType

aml = client.core.config().get(CoreType.AML)

if aml:
    config = [
        {
            "name": field.name,
            "data": {"type": field.data.type, "value": 70 if field.name == "threshold" else field.data.value},
        }
        for field in aml.config
    ]
    client.core.configure({CoreType.AML: {"enabled": True, "provider": aml.provider, "config": config}})
```

How the secrets travel:

- a `password` field sent back as `***` **keeps the secret** in place — as long as the provider stays the same: a new provider needs its secrets in full;
- an empty value erases the secret;
- the values of the `password` fields sent — 8 characters or more — never appear in a `BitgenError`, even when the answer echoes the request — as sent, or escaped by a JSON encoder, once or more;
- a field is a secret by the `type` it is written with: send each field back with the `data.type` `config()` gave it — a secret written under another type is stored, and read back, in clear.

A `webhook` field is written by BITGEN, whatever is sent. **Changing a provider takes effect at once** — every call of the organization goes through the new one — and emails a DORA report of the change to the owner of the organization.

Needs a session: a client built on an API key is refused before any request.

## Errors

In addition to the [common errors](../errors.md#common-errors):

| Status | `code` | Meaning |
|---|---|---|
| `400` | `invalid_core_status` | `state` is neither `ENABLED` nor `DISABLED` |
| `404` | `unknown_asset` | `list`: unknown `asset` |
| `400` | `invalid_core_payload` | `configure`: a type without `enabled`, or enabled without `provider` and `config` |
| `400` | `invalid_core_config_schema` | `configure`: the fields sent are not exactly those of the connector |
| `403` | `forbidden_permission` | `config`, `configure`: the caller does not hold the right this call needs in this organization |
| `403` | `identity_not_verified` | `config`, `configure`: the identity file of the caller is not validated, and this organization asks for it |
| `404` | `unknown_core` | `get`: unknown connector — `configure`: a `provider` that is not an enabled connector of this type |
| `404` | `unknown_organization` | `config`, `configure`: no such organization |
| `410` | `organization_closed` | `config`, `configure`, with a session: the organization is closed |
| `424` | `unknown_core_type` | `type` — or a type of `configure` — is not one of the connector types |

## Related

- [Staking](staking.md) — `client.staking.providers()` is `list` filtered on `STAKING`
- [Assets](../concepts.md#assets) — uuid or ISO code, case
- [Extensions](extension.md) — the other half of what an organization installs
