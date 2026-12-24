"""Local Docker data boundary: direct subscription HTTPS, MCP, no general web.

One scoped host bridge firewall per real native job; bearer credentials and
provider requests never traverse an application relay. The IP allowlist plus
disabled external DNS is not a TLS hostname/path firewall (CDN IPs may be
shared). The participant's benchmark instruction still forbids external data.
"""
from contextlib import contextmanager
import ipaddress
import json
from pathlib import Path
import re
import socket
import subprocess

def validate_provider_hosts(hosts):
    if not isinstance(hosts,list) or not hosts or len(set(hosts))!=len(hosts) or any(
        not isinstance(host,str) or not re.fullmatch(r"[a-z0-9]+(?:[.-][a-z0-9]+)*\.[a-z]{2,}",host)
        for host in hosts):
        raise ValueError("Declare native provider gateway hostnames in the model+Harness configuration")
    return hosts


def provider_routes(hosts):
    return {host:sorted({str(ipaddress.IPv4Address(row[4][0])) for row in
            socket.getaddrinfo(host,443,socket.AF_INET,socket.SOCK_STREAM)})
            for host in validate_provider_hosts(hosts)}


def compose_egress(routes):
    """Resolve provider names outside the disposable Agent, retaining
    Docker's internal service DNS while disabling external DNS resolution."""
    if not routes:return ""
    validate_provider_hosts(list(routes))
    lines=["    dns: ['192.0.2.1']","    dns_opt: ['timeout:1', 'attempts:1']","    extra_hosts:"]
    for host, addresses in routes.items():
        if not addresses:raise ValueError("Missing native provider route")
        lines.extend(f'      - "{host}:{ipaddress.IPv4Address(addr)}"' for addr in addresses)
    return "\n".join(lines)+"\n"


def _run(*args):
    return subprocess.check_output(args,text=True,stderr=subprocess.PIPE).strip()


@contextmanager
def bridge_egress(network, routes, receipt):
    """Use Docker's supported DOCKER-USER host chain on only this bridge.

    The host's pre-existing root firewall rules are untouched. No additional
    capabilities are granted to Agents. Cleanup removes only our two jumps
    and owned chain names, even on model/runner exceptions.
    """
    if not routes:
        yield
        return
    if not re.fullmatch(r"copy_trading_(zeroshot|modeling)-[a-f0-9]{12}-evidence",network):
        raise ValueError("Expected a job-owned Docker evidence network")
    info=json.loads(_run("docker","network","inspect",network))[0]
    if info["Driver"]!="bridge" or info["EnableIPv6"]:
        raise RuntimeError("Expected an IPv4-only Docker bridge")
    bridge=info["Options"].get("com.docker.network.bridge.name","br-"+info["Id"][:12])
    _run("ip","link","show",bridge)
    name="MEME_"+info["Id"][:12]
    ips=sorted({str(ipaddress.IPv4Address(addr)) for addresses in routes.values() for addr in addresses})
    if not ips or any(not addresses for addresses in routes.values()):raise ValueError("Empty provider allowlist")
    def fw(*args):
        _run("sudo","-n","iptables","-w",*args)
    created=False; forward=False; incoming=False
    try:
        # The bridge itself is created by this exact job before Agents start.
        fw("-N",name);created=True
        fw("-A",name,"-o",bridge,"-j","RETURN")
        for ip in ips:fw("-A",name,"-p","tcp","-d",ip+"/32","--dport","443","-j","RETURN")
        fw("-A",name,"-j","REJECT")
        fw("-I","DOCKER-USER","1","-i",bridge,"-j",name);forward=True
        # A host gateway or host-local service goes through INPUT, not
        # DOCKER-USER. This job does not need a host service.
        fw("-I","INPUT","1","-i",bridge,"-m","comment","--comment",name,"-j","REJECT");incoming=True
        evidence={"network":network,"bridge":bridge,"chain":name,"provider_https_ipv4":routes,
            "external_dns":"disabled_by_agent_resolver_and_bridge_policy","ipv6":False,
            "mcp":"same_bridge","other_web":"reject","host_services":"reject",
            "scope":"direct provider IP+port and internal MCP, not TLS path allowlist"}
        Path(receipt).write_text(json.dumps(evidence,indent=2)+"\n")
        yield
    finally:
        if incoming:fw("-D","INPUT","-i",bridge,"-m","comment","--comment",name,"-j","REJECT")
        if forward:fw("-D","DOCKER-USER","-i",bridge,"-j",name)
        if created:
            fw("-F",name)
            fw("-X",name)
