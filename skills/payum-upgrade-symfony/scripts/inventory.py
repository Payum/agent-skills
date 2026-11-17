#!/usr/bin/env python3
"""List what a Symfony application needs to change to move its Payum integration from 1.x to 2.x.

Reads composer.json, composer.lock, the config/ directory, src/ and installed packages under vendor/,
and prints a Markdown report in three parts:

  versions   PHP, Symfony, payum/core, payum/payum-bundle and Doctrine DBAL as installed
  gateways   every installed Payum gateway package, the gateways configured under `payum.gateways`, and
             whether the installed package ships a 2.x config class (a Payum\\Core\\Config\\GatewayConfig)
  findings   each place in config/ and src/ that breaks on 2.x or uses deprecated 1.x API, with the file
             and line, grouped into "breaks" and "deprecated"

It only reads files; it writes nothing and makes no network calls. Matching is pattern based, so treat the
report as a checklist to confirm by reading the code.

Usage:
    inventory.py [project-dir]        defaults to the current directory
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SKIP_DIRS = {'vendor', 'var', 'node_modules', '.git', 'public', 'assets'}

BREAKS = [
    (r'\bpropel[12]\s*:', 'Propel storage: removed in 2.x, use doctrine, filesystem or custom'),
    (r'payum\.core_gateway_factory_builder', 'Replaced core gateway factory builder: the factory must implement Payum\\Core\\DI\\ContainerConfiguration'),
    (r'payum\.(action|api|extension)\b.*\balias\b', 'Tag `alias` on payum.action/api/extension: ignored in 2.x, the service is added next to the defaults'),
    (r'Payum\\ISO4217|payum/iso4217', 'payum/iso4217 is gone: pass nothing to GetCurrencyAction'),
    (r'Bridge\\Guzzle\\HttpClient', 'Guzzle HttpClient bridge is gone: use a PSR-18 client'),
    (r'Bridge\\Zend\\', 'Zend storage bridge is gone: use Payum\\Core\\Bridge\\Laminas\\Storage\\TableGatewayStorage'),
    (r'implements\s+[^{]*\bHttpRequestVerifierInterface\b', 'Own HTTP request verifier: must accept a PSR-7 ServerRequestInterface'),
    (r'extends\s+(\\?Payum\\Core\\Storage\\)?AbstractStorage\b|implements\s+[^{]*\bStorageInterface\b', 'Own storage: add the 2.x parameter and return types'),
    (r'implements\s+[^{]*\b(GatewayRegistryInterface|StorageRegistryInterface|GatewayFactoryRegistryInterface)\b', 'Own registry: add the 2.x parameter and return types'),
    (r'extends\s+(\\?Payum\\Core\\Security\\)?AbstractTokenFactory\b', 'Own token factory: generateUrl() gains types'),
    (r'ContainerAwareCoreGatewayFactory|ContainerAwareRegistry|CoreGatewayFactoryBuilder', 'No longer ContainerAwareInterface: call setContainer() yourself if you relied on it'),
    (r'->(number|holder|securityCode|expireAt)\b', 'May read CreditCard protected fields, always null in 2.x (confirm the class extends CreditCard)'),
]

DEPRECATED = [
    (r'create(Capture|Authorize|Refund|Notify|Payout)Token\s*\(', 'Token factory call: $payum->prepare() for capture, getTokenIssuer()->create(TokenPurpose::...) otherwise'),
    (r'getTokenFactory\s*\(', 'getTokenFactory(): use getTokenIssuer()'),
    (r'\bGet(Human|Binary)Status\b', 'Status request: read the status from the payment, only once the gateway is registered by config class'),
    (r'new\s+(Capture|Authorize|Refund|Cancel|Payout|Sync|Notify)\s*\(', '1.x request: execute the matching Payum\\Core\\Command\\*Command'),
    (r'->execute\s*\([^;]*,\s*true\s*\)', '$catchReply argument to execute(): deprecated with the requests'),
    (r'verify\s*\(\s*\$_REQUEST', 'verify($_REQUEST): pass the Symfony Request or a PSR-7 request'),
    (r'Payum\\Core\\Bridge\\Symfony\\', 'Payum\\Core\\Bridge\\Symfony: same class under Payum\\Bundle\\PayumBundle'),
    (r'EventDispatcherExtension', 'EventDispatcherExtension: listen for PSR-14 events (only for gateways registered by config class)'),
    (r'\bApiAware(Interface|Trait)\b|payum\.api\.', 'API injection by ApiAware/payum.api.*: pass the API to the constructor'),
    (r'\bHttplugClient\b|Payum\\Core\\HttpClientInterface|httplug\.(client|message_factory|stream_factory)', 'Httplug client/keys: use PSR-18/PSR-17 (payum.http_client etc.)'),
    (r'GetHttpRequestAction|RenderTemplateAction', 'Core answers GetHttpRequest/RenderTemplate itself: remove the entry'),
    (r'EndlessCycleDetectorExtension|GenericTokenFactoryExtension|PrependExtensionInterface', 'Core extension replaced by middleware'),
    (r'\bIdentificator\b', 'Identificator: use Payum\\Core\\Model\\Identity'),
    (r'\bTwigFactory\b', 'TwigFactory: use TwigUtil::registerPaths()'),
    (r'->secure\s*\(', 'CreditCardInterface::secure(): remove, setters wrap sensitive values'),
    (r'\bGatewayAwareAction\b', 'GatewayAwareAction: use GatewayAwareInterface with GatewayAwareTrait'),
    (r'(get|set)FactoryName\s*\(', 'GatewayConfig factory name accessors: put the name under the `factory` config key'),
    (r'\bnew\s+Convert\s*\(|implements\s+[^{]*\bActionInterface\b', 'Own action (Convert or other): handlers replace actions once the gateway is registered by config class'),
    (r'implements\s+[^{]*\bExtensionInterface\b', 'Own extension: move to a middleware or an event listener as you touch it'),
    (r'\bpayum\.(action|extension)\b', 'Tagged payum.action/extension: stops the build for a gateway registered by config class'),
    (r'\bdynamic_gateways\b', 'dynamic_gateways: always built from the factory name, cannot use a config class yet'),
]


def read(path: Path) -> str:
    try:
        return path.read_text(errors='replace')
    except OSError:
        return ''


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return {}


def files(root: Path, suffixes: tuple[str, ...]):
    if not root.is_dir():
        return
    for path in sorted(root.rglob('*')):
        if path.suffix in suffixes and path.is_file() and not SKIP_DIRS & set(path.relative_to(root).parts[:-1]):
            yield path


def scan(project: Path, patterns: list[tuple[str, str]]) -> list[tuple[str, int, str, str]]:
    hits = []
    targets = list(files(project / 'config', ('.yaml', '.yml', '.xml', '.php'))) + list(files(project / 'src', ('.php', '.yaml', '.yml', '.xml')))
    compiled = [(re.compile(p), why) for p, why in patterns]
    for path in targets:
        for number, line in enumerate(read(path).splitlines(), 1):
            for regex, why in compiled:
                if regex.search(line):
                    hits.append((str(path.relative_to(project)), number, line.strip()[:120], why))
    return hits


def status_subclasses(project: Path) -> list[tuple[str, int, str, str]]:
    """Entities extending Payum's Payment or Payout that already have a status of their own."""
    hits = []
    for path in files(project / 'src', ('.php',)):
        text = read(path)
        if not re.search(r'Payum\\Core\\Model\\(Payment|Payout)\b', text) or not re.search(r'\bextends\b', text):
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if re.search(r'\$status\b\s*[;=]|function\s+(get|set)Status\s*\(', line):
                hits.append((str(path.relative_to(project)), number, line.strip()[:120],
                             'Subclass of Payum Payment/Payout with its own status: 2.x adds a protected $status and a status column'))
    return hits


def config_classes(package_dir: Path) -> list[str]:
    found = []
    for path in files(package_dir, ('.php',)):
        if {'Tests', 'tests'} & set(path.parts):
            continue
        text = read(path)
        if 'Payum\\Core\\Config\\GatewayConfig' not in text:
            continue
        cls = re.search(r'^\s*(?:final\s+|abstract\s+|readonly\s+)*class\s+(\w+)[^{]*\bimplements\b[^{]*\bGatewayConfig\b', text, re.M)
        ns = re.search(r'^namespace\s+([\w\\]+);', text, re.M)
        if cls and 'abstract' not in cls.group(0):
            found.append(f'{ns.group(1)}\\{cls.group(1)}' if ns else cls.group(1))
    return found


def gateway_packages(project: Path, lock: dict) -> list[dict]:
    packages = lock.get('packages', []) + lock.get('packages-dev', [])
    result = []
    for package in packages:
        name = package.get('name', '')
        requires = package.get('require', {})
        if name in ('payum/core', 'payum/payum-bundle', 'payum/iso4217') or ('payum/core' not in requires and name != 'payum/payum'):
            continue
        result.append({
            'name': name,
            'version': package.get('version', '?'),
            'payum_core': requires.get('payum/core', 'n/a (monorepo)' if name == 'payum/payum' else '?'),
            'config_classes': config_classes(project / 'vendor' / name),
        })
    return result


def configured_gateways(project: Path) -> list[tuple[str, str, str]]:
    """(file, gateway, how) for each gateway under payum.gateways in YAML config."""
    found = []
    for path in files(project / 'config', ('.yaml', '.yml')):
        lines = read(path).splitlines()
        in_payum = in_gateways = False
        gateways_indent = gateway_indent = -1
        current = None
        for line in lines:
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            indent = len(line) - len(line.lstrip())
            key = line.strip().split(':', 1)[0].strip('\'"')
            if 0 == indent:
                in_payum, in_gateways, current = key == 'payum', False, None
                continue
            if in_payum and key == 'gateways' and not in_gateways:
                in_gateways, gateways_indent, gateway_indent = True, indent, -1
                continue
            if in_gateways and indent <= gateways_indent:
                in_gateways, current = False, None
            if not in_gateways:
                continue
            if -1 == gateway_indent or indent == gateway_indent:
                gateway_indent, current = indent, key
                found.append([str(path.relative_to(project)), current, '?'])
            elif current and key in ('factory', 'config'):
                found[-1][2] = f'{key}: {line.split(":", 1)[1].strip()}'
    return [tuple(f) for f in found]


def locked_version(lock: dict, name: str) -> str:
    for package in lock.get('packages', []) + lock.get('packages-dev', []):
        if package.get('name') == name:
            return package.get('version', '?')
    return 'not installed'


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('project', nargs='?', default='.', help='the Symfony application root (holds composer.json)')
    args = parser.parse_args()

    project = Path(args.project).resolve()
    composer = load_json(project / 'composer.json')
    lock = load_json(project / 'composer.lock')
    if not composer:
        print(f'No readable composer.json in {project}', file=sys.stderr)
        return 1
    if not lock:
        print('warning: no composer.lock, versions and gateway packages are unknown', file=sys.stderr)

    out = ['# Payum Symfony upgrade inventory', '', f'Project: `{project}`', '', '## Versions', '']
    out.append(f'- PHP constraint: `{composer.get("require", {}).get("php", "not set")}`')
    for name in ('symfony/framework-bundle', 'payum/core', 'payum/payum', 'payum/payum-bundle', 'doctrine/dbal', 'doctrine/orm', 'doctrine/mongodb-odm', 'php-di/php-di'):
        out.append(f'- {name}: `{locked_version(lock, name)}`')

    out += ['', '## Gateway packages', '', '| Package | Installed | Requires payum/core | 2.x config class in installed version |', '| --- | --- | --- | --- |']
    for p in gateway_packages(project, lock):
        classes = ', '.join(f'`{c}`' for c in p['config_classes']) or 'none'
        out.append(f'| {p["name"]} | {p["version"]} | `{p["payum_core"]}` | {classes} |')

    out += ['', '## Configured gateways', '', '| File | Gateway | Registered by |', '| --- | --- | --- |']
    for path, name, how in configured_gateways(project):
        out.append(f'| {path} | {name} | `{how}` |')

    for title, patterns in (('Breaks on 2.x', BREAKS), ('Deprecated 1.x API', DEPRECATED)):
        hits = scan(project, patterns) + (status_subclasses(project) if patterns is BREAKS else [])
        out += ['', f'## {title} ({len(hits)})', '']
        out += [f'- `{f}:{n}` {why}\n  `{code}`' for f, n, code, why in hits] or ['- none found']

    print('\n'.join(out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
