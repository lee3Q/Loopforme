"""OOO Seed 1기. 공개된 합성 사례로 납기 판정을 다시 계산한다. 외부 서비스 및 파일 저장 없음."""
import argparse
import json
import re

FIRST = r"(\d{1,2}월\s*\d{1,2}일)"
LABEL = r"납기\s*(\d{1,2}월\s*\d{1,2}일)"
COLON = r"납기\s*:?\s*(\d{1,2}월\s*\d{1,2}일)"
PRIOR = [
    ("검토 4월 2일, 납기 4월 7일", "4월 7일"),
    ("시작 5월 3일, 납기 5월 9일", "5월 9일"),
    ("납기 6월 1일, 검토 6월 4일", "6월 1일"),
    ("검토 8월 3일", "미정"),
]
NEW = ("검토 9월 1일, 납기: 9월 2일", "9월 2일")
SECOND = ("청구 10월 1일, 납기 : 10월 7일", "10월 7일")
LAST = ("검토 11월 2일, 납기:11월 14일", "11월 14일")


def extract(pattern, line):
    match = re.search(pattern, line)
    return match.group(1) if match else '미정'


def compare(sample, before, after):
    text, correct = sample
    old = extract(before, text) if before is not None else None
    new = extract(after, text)
    return dict(입력=text, 기대=correct, 기존=old, 후보=new, 일치=new==correct)


def evaluate(rows):
    if any(not r['일치'] for r in rows):
        return '기각'
    return '잠정 채택'


def replay():
    first=[compare(sample,FIRST,LABEL) for sample in PRIOR[:3]]
    if evaluate(first)=='잠정 채택':
        first.append(compare(PRIOR[-1],None,LABEL))
    yield '네 문서에서 검증한 방법',first,evaluate(first)
    if evaluate(first)!='잠정 채택':
        return
    mismatch=compare(NEW,None,LABEL)
    yield '새 형식에도 쓸 수 있을까?', [mismatch],evaluate([mismatch])
    control=compare((NEW[0].replace(':',''),NEW[1]),None,LABEL)
    cause=not mismatch['일치'] and control['일치']
    yield '콜론 하나만 뺀 대조 문장', [control], '콜론이 없으면 정상 추출' if cause else '원인 미확인'
    if not cause:
        return
    repeat=[compare(sample,LABEL,COLON) for sample in [NEW,SECOND]+PRIOR]
    if any(row['기존']!=row['기대'] for row in repeat[2:]):
        verdict='보류'
    elif evaluate(repeat)=='기각':
        verdict='기각'
    elif not all(row['기존']!=row['기대'] for row in repeat[:2]):
        verdict='기존 유지'
    else:
        verdict='보류 · 새 사례가 남았습니다'
    yield '한 곳 수정 후 비교 2건과 회귀 4건',repeat,verdict
    if verdict.startswith('보류 ·'):
        final=compare(LAST,None,COLON)
        yield '마지막 한 건', [final],evaluate(repeat+[final])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json',action='store_true',help='모든 비교 결과를 JSON으로 표시')
    parser.add_argument('--step',action='store_true',help='입력 키로 한 단계씩 보기')
    args=parser.parse_args()
    if args.json:
        print(json.dumps(list(replay()),ensure_ascii=False,indent=2))
        return
    print('OOO Seed   납기 추출   합성 사례 재현')
    for i,(title,rows,verdict) in enumerate(replay(),1):
        print(f'\n{i}. {title}')
        for row in rows:
            a=(row['기존']+' → ') if row['기존'] else ''
            mark='맞음' if row['일치'] else '틀림'
            print(f"  {row['입력']}    {a}{row['후보']}   [{mark}]")
        print('  '+verdict)
        if args.step and i<5:input('  다음 단계는 Enter')
    print('\n기존 네 건의 결과는 보존합니다. 새 판정은 확인한 입력 형식에 한합니다.')


if __name__=='__main__':
    main()
