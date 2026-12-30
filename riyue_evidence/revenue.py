"""Derived from Riyue 8922 revenue voucher reconciliation, with local-only dependencies."""
import base64, csv, io, re, sqlite3, time, hashlib
from contextlib import closing
from datetime import date
from decimal import Decimal
from .common import require

VOUCHER_HEADER=('起始日','截止日','营业收入（元）','来源凭证编号')

VOUCHER_MAX=32768

def voucher_date(value):
    require(bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}',value or '')),'凭证日期请使用 YYYY-MM-DD。')
    try:return date.fromisoformat(value)
    except ValueError:require(False,'凭证中有不存在的日期。')

def verify_vouchers(bounds, encoded):
    """Reconcile already recognized revenue in a local user-provided statement."""
    require(type(encoded) is str and len(encoded)<=4*((VOUCHER_MAX+2)//3),'凭证 CSV 超过 32 KiB。')
    try:
        raw=base64.b64decode(encoded,validate=True)
    except ValueError:require(False,'无法读取凭证，请重新选择 CSV 文件。')
    require(0<len(raw)<=VOUCHER_MAX,'请选择 32 KiB 以内的凭证 CSV。')
    try:
        reader=csv.reader(io.StringIO(raw.decode('utf-8-sig'),newline=''),strict=True)
        header=tuple(next(reader,[]))
        items=list(reader)
    except (ValueError,csv.Error):require(False,'无法读取凭证，请保存为 UTF-8 CSV。')
    require(header==VOUCHER_HEADER,'表头不匹配，请使用本页的凭证模板。')
    require(0<len(items)<=366,'需要 1 至 366 期凭证明细。')
    details=[]
    for row in items:
        require(len(row)==4,'凭证每行应有四列。')
        start,end,amount,ref=row
        left,right=voucher_date(start),voucher_date(end)
        require(left<=right,'凭证的起始日晚于截止日。')
        require(bool(re.fullmatch(r'-?[0-9]{1,12}(?:\.[0-9]{1,2})?',amount)),
                '营业收入请填元，小数最多两位，省略货币符号和千位分隔符。')
        require(bool(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:/-]{0,79}',ref)),
                '来源凭证编号须以字母或数字起始，最多 80 个字符。')
        details.append((left.toordinal(),right.toordinal(),int(Decimal(amount)*100),ref))
    details.sort()
    refs=[item[3] for item in details]
    require(len(set(refs))==len(refs),'存在重复凭证编号。')
    start,end=(voucher_date(value).toordinal() for value in bounds)
    require(details[0][0]==start and details[-1][1]==end and
            all(a[1]+1==b[0] for a,b in zip(details,details[1:])),
            '凭证日期与本题期间不完全一致，或存在缺期、重叠。')
    value=sum(item[2] for item in details)
    require(abs(value)<2**53,'汇总金额超出可显示范围。')
    with closing(sqlite3.connect(':memory:')) as db:
        db.execute('CREATE TABLE voucher (start INTEGER, end INTEGER, fen INTEGER, ref TEXT PRIMARY KEY)')
        db.executemany('INSERT INTO voucher VALUES (?,?,?,?)',details)
        check=db.execute('SELECT MIN(start),MAX(end),SUM(end-start+1),SUM(fen) FROM voucher').fetchone()
    require(check==(start,end,end-start+1,value),'独立 SQL 复算不一致。')
    sha=hashlib.sha256(raw).hexdigest()
    return dict(id='REV-CSV-'+sha[:12],source='用户提供 · 营业收入凭证表',period=bounds,
                field='已确认营业收入',value=value,unit='分',precision=2,formula='按连续期间合计已确认营业收入',
                refs=refs,sha256=sha,computedAt=time.time(),
                inputs=[dict(period=[str(date.fromordinal(left)),str(date.fromordinal(right))],value=fen,ref=ref)
                        for left,right,fen,ref in details])
