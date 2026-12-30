import argparse, base64, json, sys
from pathlib import Path
from .common import Denied, require
from .revenue import verify_vouchers, VOUCHER_MAX, voucher_date
from .ledger import reconcile


def main(argv=None):
    parser=argparse.ArgumentParser(description="Local evidence reconciliation; no model or network.")
    cmds=parser.add_subparsers(dest="mode", required=True)
    p=cmds.add_parser("revenue",help="Reconcile a UTF-8 CSV of already recognized revenue")
    p.add_argument("csv",type=Path); p.add_argument("--start",required=True); p.add_argument("--end",required=True)
    p=cmds.add_parser("simulate",help="Check a synthetic ledger JSON and pre-registered manifest")
    p.add_argument("json",type=Path)
    args=parser.parse_args(argv)
    try:
        if args.mode=="revenue":
            require(voucher_date(args.start)<=voucher_date(args.end),"期间起止无效。")
            with args.csv.open("rb") as f: raw=f.read(VOUCHER_MAX+1)
            require(len(raw)<=VOUCHER_MAX,"凭证 CSV 超过 32 KiB。")
            r=verify_vouchers([args.start,args.end],base64.b64encode(raw).decode("ascii"))
            result={"status":"PASS","scope":"SUBMITTED_STATEMENT_ONLY","receipt":r}
        else:
            with args.json.open("rb") as f: raw=f.read(256*1024+1)
            require(len(raw)<=256*1024,"模拟 JSON 超过限制。")
            obj=json.loads(raw); require(type(obj) is dict and set(obj)=={"spec","packets"},"模拟 JSON 字段错误。")
            result=reconcile(obj["spec"],obj["packets"])
        print(json.dumps(result,ensure_ascii=False,indent=2)); return 0 if result["status"]=="PASS" else 2
    except (Denied,ValueError,KeyError,TypeError,OSError,OverflowError) as exc:
        print(json.dumps({"status":"REJECTED","reason":str(exc)},ensure_ascii=False),file=sys.stderr); return 1

if __name__=="__main__": raise SystemExit(main())
