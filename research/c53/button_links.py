"""List public destinations for manual review. --check FILE makes one HEAD per reviewed address."""
import argparse, hashlib, ipaddress, json, os, pathlib, re, subprocess, time, urllib.parse as url

root = pathlib.Path(os.environ.get("C53_OUT", "button-run"))
cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("--check", type=pathlib.Path, help="approved subset of this run's list, one address per line")
args = cli.parse_args()


def external(address):
    parts = url.urlsplit(address)
    host = parts.hostname or ""
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    if (parts.scheme != "https" or host != parts.netloc or "." not in host
            or host.endswith((".invalid", ".internal", ".local", ".supabase.co", ".vercel.app"))
            or re.search(r"(?i)[?&](?:k|key|token|auth|code|signature|name|email|device)=", address)):
        return False
    if "/api/" in parts.path:
        # Two public document links use paths that also serve programmatic clients.
        if host == "www.bcb.gov.br" and parts.path == "/api/conteudo/app/normativos/exibeoutrasnormas":
            return parts.query == "p1=Comunicado&p2=45452"
        return (host == "dsbb.imf.org" and parts.path == "/api/report/getARCMetadataReportBase"
                and set(url.parse_qs(parts.query)) == {"CountryCode", "CategoryCode", "countryType", "ContainerID", "clientLocPath"}
                and url.parse_qs(parts.query)["clientLocPath"][0].startswith("https://dsbb.imf.org/"))
    return True


def links():
    for f in sorted(p for prefix in ("walk", "revisit", "press", "follow") for p in root.glob(prefix+"-*-ok.json")):
        for c in json.loads(f.read_text())["controls"]:
            for address in c["addresses"]:
                clean = url.urldefrag(address).url
                if external(clean):
                    yield clean


def probe(address):
    result = subprocess.run(["curl", "-q", "-sS", "--head", "--max-time", "12", "--connect-timeout", "5",
                             "--retry", "0", "--user-agent", "C53 public dashboard link audit (single HEAD)",
                             "--dump-header", "-", "--output", os.devnull, "--", address], capture_output=True)
    headers = result.stdout.decode("latin1", "replace")
    statuses = re.findall(r"(?m)^HTTP/[\d.]+ (\d+)", headers)
    code = int(statuses[-1]) if statuses else 0
    if re.search("(?i)robots[_ -]?(?:denied|blocked)|blocked by robots", headers):
        status = "robots blocked"
    elif re.search("(?i)(?:blocked-reason|policy.denied)", headers):
        status = "network policy"
    elif b"CONNECT tunnel failed" in result.stderr:
        status = "network tunnel blocked"
    elif result.returncode:
        status = "curl " + str(result.returncode) + " unverified"
    elif code in (404, 410):
        status = "missing at HEAD"
    elif 200 <= code < 300:
        status = "responded"
    elif 300 <= code < 400:
        status = "redirect unverified"
    elif code in (401, 403, 429, 451):
        status = "access limited"
    else:
        status = "unverified"
    return {"host": url.urlsplit(address).hostname, "code": code, "status": status}


addresses = sorted(set(links()))
if not args.check:
    print(*addresses, sep="\n")
else:
    reviewed = set(args.check.read_text().splitlines())
    assert reviewed <= set(addresses), "Only use reviewed public URLs captured by this walk"
    dest = root / "links.json"
    data = json.loads(dest.read_text()) if dest.exists() else {}
    for item in sorted(reviewed):
        key = hashlib.sha256(item.encode()).hexdigest()
        if key not in data:
            data[key] = {"status": "started"}
            dest.write_text(json.dumps(data, indent=2))
            data[key] = probe(item)
            dest.write_text(json.dumps(data, indent=2))
            print(data[key], flush=True)
            time.sleep(1)
