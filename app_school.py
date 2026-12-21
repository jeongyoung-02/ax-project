# app.py : 야간 생존수업 (선택형 텍스트 어드벤처)
import random
import time
from urllib.parse import quote

import gradio as gr

from llm import ask_role   # 학부 LLM 서버 함수

# 엔딩 종류
ESCAPE = "🌅 해피엔딩 · 탈출"
DEATH = "💀 배드엔딩 · 죽음"
GHOST = "👻 배드엔딩 · 귀신이 된 너"

# 괴담 데이터
#   장면 : (글, 선택지 목록)
#   선택지 : (버튼 글, 다음 장면, 조건)
#   조건   : get=얻는 물건, need=있어야 보이는 물건들
#   엔딩   : (엔딩 종류, 글)
STORIES = {
    "1교시 · 화장실 셋째 칸": {
        "start": "door",
        "rules": {
            "door": "답을 모르겠으면 파란색이 안전합니다.",
            "closet": "그 아이가 색을 물어도 색을 고르지 마십시오.",
            "sink": "그 아이는 거절당하는 것을 싫어합니다.",
        },
        "scenes": {
            "door": (
                "밤 12시, 수업 종이 울린다. 칠판에는 '야간 생존수업 1교시'. 정신을 차리니 구관 3층 "
                "여자화장실 앞이고, 복도 문은 잠겨 있다. 벽에 젖은 쪽지 한 장이 붙어 있다.\n\n"
                "셋째 칸 안에서 누가 훌쩍인다.",
                [("청소도구함을 연다", "closet", {"get": "두루마리 휴지"}),
                 ("세면대 밑을 살핀다", "sink", {"get": "찢어진 일기"}),
                 ("창문으로 빠져나간다", "window", {}),
                 ("셋째 칸을 세 번 두드린다", "knock", {"need": ["두루마리 휴지", "찢어진 일기"]})],
            ),
            "closet": (
                "대걸레 뒤에 새 두루마리 휴지가 하나 있다. 하얗다.",
                [("화장실을 더 살핀다", "door", {})],
            ),
            "sink": (
                "물에 번진 일기 한 쪽. '셋째 칸에서 한참 불렀다. 휴지 좀 갖다 달라고. "
                "다들 웃고 그냥 갔다. 나는 아직 기다린다.'",
                [("화장실을 더 살핀다", "door", {})],
            ),
            "knock": (
                "똑, 똑, 똑.\n\n문 밑으로 창백한 손이 스윽 나온다.\n"
                "\"빨간 휴지 줄까… 파란 휴지 줄까…?\"",
                [("\"빨간 휴지.\"", "red", {}),
                 ("\"파란 휴지.\"", "blue", {}),
                 ("\"괜찮아, 난 내 휴지 있어.\"", "refuse", {}),
                 ("아무 말 없이 휴지를 손에 쥐여 준다", "give", {})],
            ),
        },
        "endings": {
            "window": (DEATH, "3층이라는 걸 잊었다. 떨어지는 동안 화장실 창문에서 누가 손을 흔든다."),
            "red": (DEATH, "\"빨간색.\" 천장에서 붉은 것이 쏟아져 내린다. 출석부의 네 이름에 줄이 그어진다."),
            "blue": (DEATH, "\"파란색.\" 숨이 막히고 손끝이 파래진다. 그 쪽지는 누가 붙인 걸까."),
            "refuse": (GHOST, "\"너도… 그냥 가는구나.\" 문이 열리고 너를 끌어당긴다. 다음 날부터 "
                              "셋째 칸에서는 네 목소리가 색을 묻는다."),
            "give": (ESCAPE, "손이 휴지를 꼭 쥔다. \"…고마워. 처음이야.\" 셋째 칸 문이 열리자 아무도 "
                             "없고, 1교시가 끝나는 종이 울린다."),
        },
    },
    "2교시 · 열세 번째 계단": {
        "start": "stair",
        "rules": {
            "stair": "뒤에서 누가 같이 세면, 돌아보고 인원을 확인하십시오.",
            "shoes": "그 아이는 잃어버린 것을 돌려받으면 자리를 비켜 줍니다.",
            "storage": "13번째 계단은 계단이 아닙니다. 밟지 마십시오.",
        },
        "scenes": {
            "stair": (
                "'야간 생존수업 2교시'. 본관 중앙 계단은 낮에는 12칸이다. 내려가야 교실로 돌아갈 수 "
                "있다. 난간에 쪽지 한 장이 묶여 있다.\n\n"
                "위층 어둠 속에서 아주 작게 '하나…' 소리가 들린다.",
                [("신발장을 뒤진다", "shoes", {"get": "실내화 한 짝"}),
                 ("계단 밑 창고를 연다", "storage", {"get": "분필"}),
                 ("뒤를 돌아 누군지 확인한다", "turn", {}),
                 ("소리 내어 세며 내려간다", "count", {"need": ["실내화 한 짝", "분필"]})],
            ),
            "shoes": (
                "신발장 구석에 왼쪽 실내화 한 짝. 뒤꿈치에 '13번'이라고 적혀 있다.",
                [("계단으로 돌아간다", "stair", {})],
            ),
            "storage": (
                "분필 상자가 있다. 창고 벽은 온통 낙서다. '고쳐 써도 열셋은 열셋'.",
                [("계단으로 돌아간다", "stair", {})],
            ),
            "count": (
                "\"…열, 열하나, 열둘.\"\n\n바닥이어야 할 자리에 계단이 하나 더 있다. "
                "맨발 하나가 그 위에 서 있다.",
                [("\"열셋\" 하고 밟고 내려선다", "step", {}),
                 ("분필로 '12'라고 고쳐 쓰고 밟는다", "chalk", {}),
                 ("처음부터 다시 세며 올라간다", "again", {}),
                 ("실내화를 올려놓고 건너뛴다", "shoe", {})],
            ),
        },
        "endings": {
            "turn": (GHOST, "인원은 둘이다. 그 아이가 웃으며 앞서 내려간다. 남은 너는 매일 밤 "
                            "열세 번째 칸에서 누가 밟아 주기를 기다린다."),
            "step": (DEATH, "발밑이 사라진다. 누군가 아래에서 '열넷, 열다섯' 하고 계속 세어 준다."),
            "chalk": (DEATH, "글씨가 스르르 '13'으로 돌아온다. 맨발이 네 발목을 밟는다."),
            "again": (GHOST, "올라갈수록 계단이 늘어난다. 천 칸쯤에서 네 목소리만 남아 "
                             "아래층 학생의 뒤를 따라 센다."),
            "shoe": (ESCAPE, "맨발이 실내화에 쏙 들어간다. \"찾았다.\" 발소리가 타닥타닥 멀어지고, "
                             "너는 1층에 서 있다. 2교시 끝."),
        },
    },
    "3교시 · 눈이 움직이는 초상화": {
        "start": "art",
        "rules": {
            "art": "그림이 마음에 들지 않으면 찢으십시오.",
            "box": "초상화가 완성되면 모델과 자리를 바꿉니다.",
            "drawer": "화가는 더 그리고 싶은 얼굴이 생기면 붓을 옮깁니다.",
        },
        "scenes": {
            "art": (
                "'야간 생존수업 3교시'. 미술실 이젤 위에서 붓이 혼자 움직인다. 그려지는 얼굴은 너다. "
                "석고상 목에 쪽지 한 장이 걸려 있다.\n\n"
                "이제 눈동자만 남았다.",
                [("화구함을 뒤진다", "box", {"get": "흰 물감"}),
                 ("준비실 서랍을 연다", "drawer", {"get": "손거울"}),
                 ("초상화를 당장 찢는다", "tear", {}),
                 ("붓 앞에 선다", "brush", {"need": ["흰 물감", "손거울"]})],
            ),
            "box": (
                "굳지 않은 흰 물감이 있다. 튜브에 '덮어도 밑그림은 남는다'라고 적혀 있다.",
                [("미술실을 더 살핀다", "art", {})],
            ),
            "drawer": (
                "손거울과 함께 낡은 스케치북이 있다. 모든 장이 얼굴 없는 자화상이다. "
                "'내 얼굴이 기억나지 않아'.",
                [("미술실을 더 살핀다", "art", {})],
            ),
            "brush": (
                "붓끝이 초상화의 눈에 닿으려 한다. 석고상들의 눈동자가 일제히 너에게 돌아간다.",
                [("\"정말 잘 그린다!\"라고 칭찬한다", "praise", {}),
                 ("흰 물감으로 초상화의 눈을 덮는다", "paint", {}),
                 ("손거울을 화가 쪽으로 비춘다", "mirror", {}),
                 ("복도로 도망친다", "run", {})],
            ),
        },
        "endings": {
            "tear": (DEATH, "종이가 찢어지는 소리가 네 안에서 난다. 그 쪽지만 글씨가 새것이었다."),
            "praise": (GHOST, "붓이 신나게 눈을 그려 넣는다. 눈을 깜빡이니 너는 액자 안이고, "
                              "네가 미술실을 나간다."),
            "paint": (GHOST, "흰 물감 밑에서 눈이 번쩍 뜨인다. 덮어도 그림은 완성돼 있었다. "
                             "너는 눈만 움직이는 초상화가 된다."),
            "run": (DEATH, "복도 끝의 문을 열면 미술실이다. 다시 열어도 미술실이다. 뒤에서 "
                           "마지막 점을 찍는 소리가 난다."),
            "mirror": (ESCAPE, "\"아… 내 얼굴.\" 붓이 스케치북으로 옮겨 간다. 네 초상화의 눈은 "
                               "끝내 비어 있고, 3교시 종이 울린다."),
        },
    },
    "4교시 · 혼자 치는 피아노": {
        "start": "music",
        "rules": {
            "music": "마지막 음은 당신이 눌러 주십시오.",
            "chair": "연주자가 이름을 물으면 본인의 이름을 말하지 마십시오.",
            "cabinet": "연주자는 자기 이름을 되찾고 곡을 끝내야 돌아갑니다.",
        },
        "scenes": {
            "music": (
                "'야간 생존수업 4교시', 마지막 시간. 음악실에서 아무도 없는 피아노가 같은 마디만 "
                "되풀이한다. 수칙이 적혀 있던 게시판은 거의 다 뜯겨 나갔다.\n\n"
                "문에는 볼펜으로 쓴 쪽지 한 장만 붙어 있다.",
                [("객석 의자 밑을 살핀다", "chair", {"get": "낡은 명찰"}),
                 ("악보장을 뒤진다", "cabinet", {"get": "마지막 악보"}),
                 ("박수를 쳐서 연주를 멈춘다", "clap", {}),
                 ("피아노에 다가간다", "piano", {"need": ["낡은 명찰", "마지막 악보"]})],
            ),
            "chair": (
                "명찰이 떨어져 있다. '1998년 2학년 한서윤'. 뒷면에 '내 이름을 돌려줘'.",
                [("음악실을 더 살핀다", "music", {})],
            ),
            "cabinet": (
                "뜯겨 나간 악보 마지막 장이다. 연필로 '끝까지 치고 싶었어'.",
                [("음악실을 더 살핀다", "music", {})],
            ),
            "piano": (
                "연주가 뚝 멈춘다. 빈 의자가 삐걱 돌아간다.\n\n\"있잖아… 내 이름이 뭐였지?\"",
                [("내 이름을 말한다", "myname", {}),
                 ("마지막 음을 직접 누른다", "lastnote", {}),
                 ("\"몰라\" 하고 뒷걸음친다", "dontknow", {}),
                 ("\"한서윤\"이라 부르고 악보를 올려 준다", "free", {})],
            ),
        },
        "endings": {
            "clap": (DEATH, "박수가 멈추지 않는다. 네 손이 아니다. 어두운 객석 가득한 손들이 "
                            "앙코르를 외치며 너를 덮친다."),
            "myname": (GHOST, "\"맞다, 그게 내 이름이었지.\" 누군가 네 이름을 입고 나간다. "
                              "너는 이름 없이 건반 앞에 남는다."),
            "lastnote": (GHOST, "손가락이 건반에서 떨어지지 않는다. 끝낼 수 없는 곡은 이제 네 것이다."),
            "dontknow": (DEATH, "\"다들 모른대.\" 피아노 뚜껑이 입처럼 크게 벌어진다."),
            "free": (ESCAPE, "곡이 끝까지 흐른다. \"고마워.\" 창밖이 밝아 오고 칠판의 글씨가 "
                             "바뀐다. '생존수업 종료'."),
        },
    },
}

def available(name, scene_id, items):
    """지금 고를 수 있는 선택지만 골라냄"""
    _, choices = STORIES[name]["scenes"][scene_id]
    result = []
    for label, target, rule in choices:
        if not set(rule.get("need", [])) <= set(items):
            continue                       # 필요한 물건이 없으면 숨김
        if rule.get("get") in items:
            continue                       # 이미 주운 곳은 숨김
        result.append((label, target, rule))
    return result


def bag(items):
    return "🎒 " + (", ".join(items) if items else "없음")


def screen(state, log):
    """화면에 보낼 값 : 상태, 이야기, 소지품, 선택지 버튼 4개"""
    choices = []
    if state["scene"] in STORIES[state["name"]]["scenes"]:
        choices = available(state["name"], state["scene"], state["items"])
    buttons = [
        gr.update(value=choices[i][0], visible=True, interactive=True)
        if i < len(choices) else gr.update(visible=False)
        for i in range(4)
    ]
    found = state["rules"]
    total = len(STORIES[state["name"]]["rules"])
    rules = f"찾은 수칙 {len(found)}/{total}\n" + "\n".join("• " + r for r in found)
    state = {**state, "log": log}          # 지금 화면의 글을 기억
    # 돌아가기 버튼은 엔딩(선택지가 없는 화면)에서만 보임
    back = gr.update(visible=not choices and bool(state["history"]), interactive=True)
    return [state, log, rules, bag(state["items"]), *buttons, back]


# 등급은 코드로 정하고, AI는 평가 글만 씀
GRADES = {ESCAPE: "A", GHOST: "D", DEATH: "F"}

# AI에게 맡기는 역할 : 생존수업 담임
TEACHER = """너는 '야간 생존수업'의 담임 선생님이야. 학생의 행동 기록을 보고 성적표의 평가를 써.
규칙:
- 쉬운 표준어로 짧은 두 문장만 써. 첫 문장은 학생이 한 행동, 둘째 문장은 결과에 대한 한마디.
- 무뚝뚝한 반말로, 모든 문장은 '~했다', '~구나', '~해라'처럼 끝내.
- 비유, 멋 부린 표현, 어려운 한자어는 쓰지 마. 맞춤법과 조사를 정확히 써.
- 기록에 있는 행동만 말하고 없는 일은 지어내지 마. 욕설, 조롱, 잔인한 묘사는 하지 마.
예) 창문으로 나가려고 했다. 다음에는 주변부터 살펴라."""


def report_card(name, kind, path, items):
    """생존 기록부 (결말이 났을 때 AI 요청 한 번)"""
    record = (f"수업: {name}\n결말: {kind}\n행동: {' → '.join(path)}\n"
              f"챙긴 물건: {', '.join(items) or '없음'}")
    try:
        comment = " ".join(ask_role(TEACHER, record).split())
    except Exception:
        comment = ""
    if not comment or len(comment) > 200:   # 실패하거나 너무 길면 기본 문구
        comment = "(선생님이 말없이 출석부를 덮었다.)"
    return (f"📋 생존 기록부\n등급 : {GRADES[kind]}   |   행동 {len(path)}번\n"
            f"담임 평가 : {comment}")


def start(name):
    first = STORIES[name]["start"]
    state = {"name": name, "scene": first, "items": [],
             "rules": [STORIES[name]["rules"][first]], "history": [], "path": []}
    return screen(state, STORIES[name]["scenes"][first][0]
                  + f"\n\n📜 쪽지 : {state['rules'][0]}")


def choose(number, state):
    story = STORIES[state["name"]]
    label, target, rule = available(state["name"], state["scene"], state["items"])[number]

    items = list(state["items"])
    if "get" in rule:
        items.append(rule["get"])          # 물건 줍기
    before = {k: v for k, v in state.items() if k != "history"}   # 고르기 전 모습
    state = {**state, "scene": target, "items": items,
             "history": state["history"] + [before],
             "path": state["path"] + [label]}

    log = f"▶ {label}\n\n"          # 지금 장면만 보여줌
    if target in story["endings"]:
        kind, text = story["endings"][target]
        log += f"{text}\n\n━━ {kind} ━━\n'게임 시작'을 누르면 다시 도전할 수 있어."
        log += "\n\n" + report_card(state["name"], kind, state["path"], items)
    else:
        if "get" in rule:
            log += f"[획득: {rule['get']}]\n"
        log += story["scenes"][target][0]
        rule_text = story["rules"].get(target)
        if rule_text and rule_text not in state["rules"]:
            state["rules"] = state["rules"] + [rule_text]   # 새 수칙 발견
            log += f"\n\n📜 수칙 발견 : {rule_text}"
    return screen(state, log)


def go_back(state):
    """직전 장면으로 되돌림 (소지품과 찾은 수칙도 그때 상태로)"""
    before = state["history"][-1]
    state = {**before, "history": state["history"][:-1]}
    return screen(state, state["log"])


def lock():
    """처리하는 동안 버튼을 잠금 (여러 번 눌리는 것 방지)"""
    return [gr.update(interactive=False) for _ in range(6)]


def unlock_next(state, opened):
    """탈출했으면 다음 교시를 열어 줌 → (열린 교시 수, 교시 선택 칸)"""
    names = list(STORIES)
    ending = STORIES[state["name"]]["endings"].get(state["scene"])
    index = names.index(state["name"])
    if not ending or ending[0] != ESCAPE or index + 1 < opened:
        return opened, gr.update()          # 새로 열 교시가 없음
    if index + 1 == len(names):
        gr.Info("🎓 모든 교시에서 살아남았어!")
        return opened, gr.update()
    opened = index + 2
    gr.Info(f"🔓 {opened}교시가 열렸어! '게임 시작'을 눌러.")
    return opened, gr.update(choices=names[:opened], value=names[index + 1])


# 배경 선 그림 (SVG). 그림 파일 없이 코드로 그림
STALL = ("<path d='M60 280V20M340 280V20M110 30H290V250H110Z'/>"
         "<path d='M266 140v26M110 70h-8M110 210h-8M140 262h120'/>")
CLOSET = ("<path d='M100 16H300V284H100ZM200 16V284M188 136v28M212 136v28'/>"
          "<path d='M122 40h40M122 52h40M238 40h40M238 52h40'/>")
SINK = ("<path d='M130 14H270V130H130ZM208 14L190 56L216 80L196 114M190 56L150 70'/>"
        "<path d='M186 168V148q0-12 16-12t16 16v8'/><circle cx='154' cy='162' r='7'/>"
        "<circle cx='246' cy='162' r='7'/><path d='M80 174H320L300 214q-8 14-28 14H128"
        "q-20 0-28-14ZM188 228v34q0 14 18 14h8v20M212 228v26h22v42'/>")
WINDOW = ("<path d='M80 30H320V250H80ZM200 30V250M80 140H320M66 262H334'/>"
          "<path d='M286 52a18 18 0 1 0 6 30a22 22 0 0 1-6-30'/>")

# 2교시 : 계단, 신발장, 분필 상자, 맨발
STAIR = "<path d='M40 270H100V232H160V194H220V156H280V118H360M60 190L330 40M100 232V170M220 156V102'/>"
SHOES = ("<path d='M80 30H320V270H80ZM80 110H320M80 190H320M160 30V270M240 30V270'/>"
         "<path d='M172 176q0-20 22-18l12 8h20v14h-54Z'/>")
CHALK = ("<path d='M100 150H300V260H100ZM100 150L130 110H330L300 150M330 110V220L300 260'/>"
         "<path d='M130 130l60-70 16 14-52 64M226 134l20-86 20 5-16 82'/>")
FOOT = ("<path d='M60 250H340M90 250v30M310 250v30'/>"
        "<path d='M170 246q-22-6-14-50q8-34 4-80h56q-6 50 14 84q30 16 62 24q22 22-12 24Z'/>"
        "<path d='M292 232v14M276 228v18'/>")

# 3교시 : 이젤 초상화, 화구함, 서랍의 손거울, 붓
EASEL = ("<path d='M130 30H270V200H130ZM120 200H280M150 200L110 285M250 200L290 285M200 200V270'/>"
         "<ellipse cx='200' cy='105' rx='38' ry='50'/><path d='M172 180q28-26 56 0'/>"
         "<circle cx='186' cy='100' r='5'/><circle cx='214' cy='100' r='5'/>")
PAINTBOX = ("<path d='M70 130H330V260H70ZM70 130L100 60H360L330 130M360 60V190L330 260'/>"
            "<path d='M100 160h36v70h-36ZM160 160h36v70h-36ZM220 160h36v70h-36ZM112 160v-16h12v16'/>")
MIRROR = ("<circle cx='200' cy='110' r='80'/><circle cx='200' cy='110' r='64'/>"
          "<path d='M188 190L180 280H220L212 190M170 70L196 118L180 140M196 118L238 100'/>")
BRUSH = ("<path d='M100 260L240 110M112 272L252 122M240 110l26-44q22-26 40-30q-6 24-28 44l-26 42Z'/>"
         "<path d='M60 90q40-34 80 0q-40 34-80 0Z'/><circle cx='100' cy='90' r='11'/>")

# 4교시 : 피아노, 객석 의자, 악보장, 악보
PIANO = ("<path d='M60 40H340V180H60ZM40 180H360V220H40ZM60 220V285M340 220V285M140 70H260V130H140Z'/>"
         "<path d='M80 180v40M120 180v40M160 180v40M200 180v40M240 180v40M280 180v40M320 180v40'/>")
CHAIR = ("<path d='M130 30H270V150H130ZM110 160H290L270 185H130ZM135 185L120 285M265 185L280 285M130 150v10M270 150v10'/>"
         "<path d='M175 250h60v26h-60ZM185 263h40'/>")
CABINET = ("<path d='M90 20H310V280H90ZM90 107H310M90 194H310M180 63h40M180 150h40M180 237h40'/>")
SCORE = ("<path d='M100 20H300V270l-30-14-28 18-34-16-30 18-36-16-42 10Z'/>"
         "<path d='M125 70h150M125 84h150M125 98h150M125 160h150M125 174h150M125 188h150'/>"
         "<circle cx='160' cy='98' r='7'/><path d='M167 98V52l30 8'/><circle cx='232' cy='188' r='7'/><path d='M239 188v-46'/>")

# 장면 이름 → 그림 (장면 이름은 교시끼리 겹치지 않음)
ART = {
    "door": STALL, "closet": CLOSET, "sink": SINK, "knock": STALL, "window": WINDOW,
    "red": STALL, "blue": STALL, "refuse": STALL, "give": STALL,
    "stair": STAIR, "shoes": SHOES, "storage": CHALK, "count": FOOT,
    "turn": STAIR, "step": FOOT, "chalk": FOOT, "again": STAIR, "shoe": SHOES,
    "art": EASEL, "box": PAINTBOX, "drawer": MIRROR, "brush": BRUSH,
    "tear": EASEL, "praise": EASEL, "paint": EASEL, "run": EASEL, "mirror": MIRROR,
    "music": PIANO, "chair": CHAIR, "cabinet": CABINET, "piano": PIANO,
    "clap": CHAIR, "myname": PIANO, "lastnote": PIANO, "dontknow": PIANO, "free": SCORE,
}


def art(state):
    """지금 장면의 작은 그림 (그림이 없으면 빈 글)"""
    shape = ART.get(state["scene"])
    if not shape:
        return ""
    svg = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 400 300' fill='none' "
           "stroke='#aebbe0' stroke-width='3' stroke-linecap='round' "
           f"stroke-linejoin='round' opacity='0.7'>{shape}</svg>")
    return (f'<img src="data:image/svg+xml,{quote(svg)}" alt="" '
            'style="display:block;height:110px;margin:0 auto">')


KNOCK_CHANCE = 0.3   # 탐색 중 '쾅!' 이 나올 확률 (0이면 안 나옴)

# 엔딩 연출 : 결말 종류 → (화면 효과 이름, 큰 글씨)
EFFECTS = {DEATH: ("death", "사  망"), GHOST: ("ghost", "너는 이제…"), ESCAPE: ("escape", "탈  출")}


def effect(state):
    """결말이면 화면 전체에 덮는 효과를 돌려줌 (아니면 빈 글)"""
    ending = STORIES[state["name"]]["endings"].get(state["scene"])
    if not ending:
        if random.random() >= KNOCK_CHANCE:
            return ""
        # 갑작스러운 흔들림 (글씨 없이 화면만)
        return f'<div class="fx-knock" data-t="{time.time()}"></div>'
    kind, word = EFFECTS[ending[0]]
    # data-t : 같은 결말이 또 나와도 효과가 다시 재생되게 함
    return f'<div class="fx fx-{kind}" data-t="{time.time()}"><span>{word}</span></div>'


THEME = gr.themes.Base(primary_hue="red", neutral_hue="slate")

CSS = """
/* 달빛이 드는 어두운 복도 */
body, .gradio-container {
    background:
        radial-gradient(circle at 85% 8%, rgba(190,205,255,.16), transparent 28%),
        radial-gradient(ellipse at 50% 115%, rgba(150,0,0,.38), transparent 60%),
        repeating-linear-gradient(90deg, transparent 0 150px, rgba(255,255,255,.025) 150px 154px),
        #07070c !important;
    background-attachment: fixed !important;
}
.gradio-container { max-width: 100% !important; min-height: 100vh; }
.gradio-container main { width: 100% !important; max-width: 760px !important; margin: 0 auto !important; }
h2 {
    color: #d8404a !important; text-align: center; letter-spacing: 6px;
    text-shadow: 0 0 14px rgba(220,30,40,.8);
    animation: flicker 5s infinite;
}
p { text-align: center; color: #b9b9c6 !important; }
/* 낡은 전등처럼 가끔 깜빡임 */
@keyframes flicker { 0%, 91%, 95%, 100% { opacity: 1; } 93% { opacity: .35; } 97% { opacity: .7; } }
.block { background: rgba(16,14,22,.88) !important; border-color: #3a1a22 !important; }
input { background: transparent !important; }
textarea {
    background: #0c0b11 !important; color: #e6e1d8 !important;
    font-family: 'Batang', 'Nanum Myeongjo', serif !important;
}
textarea { font-size: 16px !important; line-height: 1.8 !important; }
button.secondary {
    background: #17121a !important; color: #e6e1d8 !important; border: 1px solid #5a1f2a !important;
}
button.secondary:hover { background: #3b0d15 !important; box-shadow: 0 0 14px rgba(200,20,40,.55); }
button.primary { background: #7d0f1c !important; color: #fff !important; }

/* 그림·효과를 담는 빈 칸은 보이지 않게 */
.bare { background: transparent !important; border: none !important; min-height: 0 !important;
        height: 0 !important; padding: 0 !important; margin: -8px 0 !important; overflow: visible !important; }
/* 엔딩 연출 : 화면을 덮었다가 사라짐 (클릭은 그대로 됨) */
.fx {
    position: fixed; inset: 0; z-index: 9999; pointer-events: none;
    display: flex; align-items: center; justify-content: center;
}
.fx span { font-family: 'Batang', serif; font-size: 72px; font-weight: bold; }
/* 죽음 : 붉게 번쩍 + 흔들림 */
.fx-death { background: radial-gradient(circle, rgba(120,0,0,.75), #2a0000 85%); animation: fade 2.2s forwards; }
.fx-death span { color: #ff2b2b; text-shadow: 0 0 30px #000; animation: zoom 2.2s forwards; }
body:has(.fx-death) :is(textarea, button, h2) { animation: shake .7s; }   /* 효과 칸은 빼고 흔듦 */
/* 갑작스러운 흔들림 */
body:has(.fx-knock) :is(textarea, button, h2) { animation: shake .5s; }
/* 귀신 : 서서히 흐려지고 색이 빠짐 */
.fx-ghost { backdrop-filter: blur(7px) grayscale(1); background: rgba(150,170,200,.28); animation: slow 3.5s forwards; }
.fx-ghost span { color: #dfe8ff; text-shadow: 0 0 25px #8fa8ff; letter-spacing: 8px; }
/* 탈출 : 부드러운 새벽빛이 퍼짐 */
.fx-escape { background: radial-gradient(circle, rgba(215,218,226,.8), rgba(170,176,192,.45) 55%, rgba(120,128,150,.15)); animation: slow 3.2s forwards; }
.fx-escape span { color: #222222; }
@keyframes fade { 0% { opacity: 0; } 8%, 60% { opacity: 1; } 100% { opacity: 0; visibility: hidden; } }
@keyframes slow { 0% { opacity: 0; } 35%, 70% { opacity: 1; } 100% { opacity: 0; visibility: hidden; } }
@keyframes zoom { from { transform: scale(.7); } to { transform: scale(1.25); } }
@keyframes shake {
    0%, 100% { transform: translate(0, 0); } 20% { transform: translate(-14px, 6px); }
    40% { transform: translate(12px, -8px); } 60% { transform: translate(-9px, -4px); }
    80% { transform: translate(7px, 5px); }
}
"""

DARK_JS = "() => document.body.classList.add('dark')"   # 항상 어두운 화면

with gr.Blocks(title="야간 생존수업") as app:
    gr.Markdown("## 👻 야간 생존수업\n수칙을 직접 찾아. 단, **전부 믿지는 마.** 교시마다 결말은 3가지.")
    with gr.Row(equal_height=True):
        story_pick = gr.Dropdown(list(STORIES)[:1], value=list(STORIES)[0],
                                 label="교시 선택 (탈출하면 다음 교시가 열려)")
        start_button = gr.Button("게임 시작", variant="primary")
    bag_box = gr.Textbox(show_label=False, value=bag([]), interactive=False)
    art_box = gr.HTML("")   # 장면 그림
    story_box = gr.Textbox(label="이야기", lines=10, max_lines=20, interactive=False,
                           elem_id="story")
    choice_buttons = [gr.Button(visible=False) for _ in range(4)]
    back_button = gr.Button("↩ 직전 장면으로", visible=False)
    with gr.Accordion("📜 내가 찾은 수칙", open=True):
        rules_box = gr.Textbox(show_label=False, lines=4, max_lines=20, interactive=False)

    fx_box = gr.HTML("", elem_classes="bare")   # 엔딩 연출이 그려지는 곳

    game = gr.State({})   # 지금 괴담, 장면, 소지품
    opened = gr.State(1)   # 열린 교시 수
    all_buttons = [start_button, *choice_buttons, back_button]
    outputs = [game, story_box, rules_box, bag_box, *choice_buttons, back_button]
    unlock = lambda: gr.update(interactive=True)

    start_button.click(start, story_pick, outputs).then(lambda: "", outputs=fx_box
        ).then(art, game, art_box)
    back_button.click(lock, outputs=all_buttons).then(
        go_back, game, outputs).then(art, game, art_box).then(lambda: "", outputs=fx_box
        ).then(unlock, outputs=start_button)

    for i, button in enumerate(choice_buttons):
        button.click(lock, outputs=all_buttons).then(lambda: "", outputs=fx_box).then(
            lambda s, n=i: choose(n, s), game, outputs
        ).then(art, game, art_box
        ).then(effect, game, fx_box
        ).then(unlock_next, [game, opened], [opened, story_pick]
        ).then(unlock, outputs=start_button)

if __name__ == "__main__":
    app.launch(inbrowser=True, theme=THEME, css=CSS, js=DARK_JS)
