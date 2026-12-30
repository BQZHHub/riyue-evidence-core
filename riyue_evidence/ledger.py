"""Extracted from Riyue 8923 evidence-bound simulation reconciliation."""
import re, sqlite3
from contextlib import closing
from . import revenue as revenue22
from .common import digest, require

FIELDS = {
    'sales': '确认销售（退前）', 'refunds': '入账退款',
    'cost': '退款调整后销售成本', 'expense': '经营费用',
    'tax': '本场景税费', 'cash_received': '实收销售款（退前）',
    'cash_refund': '实付退款',
}

OUTPUTS = {
    'revenue': ('营业收入', ('sales', 'refunds'), 'sales-refunds'),
    'gross': ('毛利', ('sales', 'refunds', 'cost'), 'sales-refunds-cost'),
    'profit': ('场景利润', ('sales', 'refunds', 'cost', 'expense', 'tax'),
               'sales-refunds-cost-expense-tax'),
    'net_receipts': ('销售净收款', ('cash_received', 'cash_refund'), 'cash_received-cash_refund'),
}

ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')

SCAN_LIMIT = 200

def fields(obj, expected):
    require(type(obj) is dict and set(obj) == set(expected), '提交字段与凭证协议不一致。')

def identifier(value):
    require(type(value) is str and ID.fullmatch(value), '任务或凭证编号无效。')
    return value

def period(value):
    require(type(value) is list and len(value) == 2 and all(type(x) is str for x in value), '期间无效。')
    require(revenue22.voucher_date(value[0]) <= revenue22.voucher_date(value[1]), '期间起止无效。')
    return value

def start(spec):
    require(type(spec) is dict,'业务需求应为对象。')
    kind=spec.get('source')
    expected=('scenario', 'source', 'subject', 'currency', 'period')
    fields(spec, (*expected,'manifest') if kind=='simulation' else expected)
    require(kind == 'simulation', '独立示例仅接受明确标记的模拟账目。')
    require(type(spec['subject']) is str and 0 < len(spec['subject']) <= 80 and spec['currency'] == 'CNY',
            '请填写主体及人民币口径。')
    require(spec['scenario'] in ('revenue','review'), '请指定营收核对或经营复盘。')
    require(kind != 'public' or spec['scenario'] == 'revenue', '公开年报只核对已披露科目。')
    require(kind != 'simulation' or (spec['subject'].startswith('SIM-') and identifier(spec['subject'])),
            '独立模拟主体必须以 SIM- 开头。')
    period(spec['period'])
    if kind=='simulation':
        manifest=spec['manifest']
        fields(manifest, required_fields(spec))
        for entry in manifest.values():
            fields(entry,('count','sha256'))
            require(type(entry['count']) is int and 0<entry['count']<=SCAN_LIMIT and
                    type(entry['sha256']) is str and re.fullmatch('[a-f0-9]{64}',entry['sha256']),
                    '模拟资料完整性清单无效。')
    return spec

def required_fields(spec):
    return ('sales','refunds') if spec['scenario']=='revenue' else tuple(FIELDS)

def statements(spec, submission, prior):
    fields(submission, ('coverage', 'records'))
    coverage, rows = submission['coverage'], submission['records']
    require(type(coverage) is list and coverage and all(type(x) is str and x in FIELDS for x in coverage)
            and len(set(coverage)) == len(coverage), '每次须明确完整交付的科目。')
    require(spec['scenario']!='revenue' or set(coverage)<={'sales','refunds'},
            '营收单项只接收确认销售与入账退款，请用经营复盘核对其他科目。')
    require(not set(coverage) & {k for p in prior for k in p['coverage']}, '已签收科目有冲突，请人工复核原任务。')
    require(type(rows) is list and 0 < len(rows) <= SCAN_LIMIT, '凭证行数超出范围。')
    refs = {r['ref'] for p in prior for r in p['records']}
    for row in rows:
        fields(row, ('ref','kind','day','amount','subject','currency'))
        ref = identifier(row['ref'])
        require(ref.startswith('SIM-') and ref not in refs, '凭证重复或缺少模拟编号。')
        refs.add(ref)
        require(type(row['kind']) is str and row['kind'] in coverage and row['subject'] == spec['subject']
                and row['currency'] == spec['currency'], '凭证主体、币种或完整性声明不符。')
        require(type(row['day']) is str, '凭证日期无效。')
        revenue22.voucher_date(row['day'])
        require(spec['period'][0] <= row['day'] <= spec['period'][1], '凭证跨期。')
        require(type(row['amount']) is int and 0 <= row['amount'] < 10**12, '金额须为非负整数分。')
    require(set(coverage) == {row['kind'] for row in rows}, '完整科目须有凭证，零额也须显式记录。')
    for kind in coverage:
        enrolled=spec['manifest'][kind]
        matched=sorted((r for r in rows if r['kind']==kind), key=lambda r:r['ref'])
        require(enrolled==dict(count=len(matched),sha256=digest(matched)),
                '凭证行数或内容与任务登记的来源清单不一致。')
    return dict(submission, fingerprint=digest(submission))

def calculate(submissions, stamp, task, spec):
    rows = [r for packet in submissions for r in packet['records']]
    if not rows:
        return {}
    by_kind = {k:[row for row in rows if row['kind']==k] for k in FIELDS}
    facts = {}
    with closing(sqlite3.connect(':memory:')) as db:
        db.execute('CREATE TABLE ledger(kind TEXT, amount INTEGER)')
        db.executemany('INSERT INTO ledger VALUES (?,?)',[(r['kind'],r['amount']) for r in rows])
        totals = dict(db.execute('SELECT kind,SUM(amount) FROM ledger GROUP BY kind'))
        for key,label in FIELDS.items():
            if not by_kind[key]:continue
            value=sum(r['amount'] for r in by_kind[key])
            require(value==totals[key], '金额独立 SQL 复算不一致。')
            facts[key]=dict(id=f'{task}-{key}',field=label,value=value,formula='SUM(amount)',
                            refs=[r['ref'] for r in by_kind[key]])
        for key,(label,inputs,formula) in OUTPUTS.items():
            if not all(i in facts for i in inputs):continue
            value=facts[inputs[0]]['value']-sum(facts[i]['value'] for i in inputs[1:])
            expected,=db.execute('SELECT '+formula+' FROM (SELECT '+
                                 ','.join('(SELECT SUM(amount) FROM ledger WHERE kind=?) AS '+i for i in inputs)+')',inputs).fetchone()
            require(value==expected, '衍生金额独立 SQL 复算不一致。')
            facts[key]=dict(id=f'{task}-{key}',field=label,value=value,formula=formula,
                            refs=[facts[i]['id'] for i in inputs])
    for item in facts.values():
        item.update(source='模拟账目',period=spec['period'],currency=spec['currency'],unit='分',
                    precision=2,computedAt=stamp)
    return facts

def reconcile(spec, packets, task="SIM-TASK", stamp=0):
    identifier(task)
    require(task.startswith("SIM-"), "模拟任务须以 SIM- 开头。")
    start(spec)
    require(type(packets) is list and len(packets) <= len(FIELDS), "凭证批次无效。")
    checked=[]
    for packet in packets:
        checked.append(statements(spec, packet, checked))
    facts=calculate(checked, stamp, task, spec)
    missing=[kind for kind in required_fields(spec) if kind not in facts]
    return {"status": "PARTIAL" if missing else "PASS", "scope": "SIMULATION_ONLY", "missing": missing, "facts": facts, "evidence_fingerprints": [x["fingerprint"] for x in checked]}
