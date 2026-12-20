"""Container healthcheck: SNMP GET sysUpTime.0 from the local agent (exit 0 = healthy)."""
import asyncio
import sys

from pysnmp.hlapi.v3arch.asyncio import (
    CommunityData, ContextData, ObjectIdentity, ObjectType, SnmpEngine,
    UdpTransportTarget, get_cmd)


async def main() -> int:
    target = await UdpTransportTarget.create(("127.0.0.1", 161), timeout=1, retries=2)
    err, status, _, binds = await get_cmd(
        SnmpEngine(), CommunityData("public"), target, ContextData(),
        ObjectType(ObjectIdentity("1.3.6.1.2.1.1.3.0")))
    if err or status:
        print(f"unhealthy: {err or status.prettyPrint()}")
        return 1
    print(f"healthy: {binds[0].prettyPrint()}")
    return 0


sys.exit(asyncio.run(main()))
