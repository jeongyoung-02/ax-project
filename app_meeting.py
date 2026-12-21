# app.py : AI 회의록 비서 (요약 3문장, 결정 사항, 할 일 표, 캘린더)
import calendar
import html
import json
import os
from datetime import date

import gradio as gr

from llm import ask_role   # 학부 LLM 서버 함수

SCHEDULE_FILE = "schedule.json"   # 일정을 저장하는 파일 (앱을 꺼도 남음)
LAST_DAY = date(2027, 12, 31)     # 일정을 넣을 수 있는 마지막 날

# 캘린더에서 고를 수 있는 달 : 이번 달 ~ 2027년 12월
MONTHS = [
    f"{y}-{m:02d}"
    for y in range(date.today().year, LAST_DAY.year + 1)
    for m in range(1, 13)
    if (y, m) >= (date.today().year, date.today().month)
]

# LLM에게 맡기는 역할 (JSON 형식으로 답하게 함)
ROLE = """너는 회의록을 정리하는 비서야. 회의 메모를 읽고 아래 JSON 형식으로만 답해.
{
  "summary": ["요약 첫째 문장", "둘째 문장", "셋째 문장"],
  "decisions": ["결정 사항"],
  "todos": [{"owner": "담당자", "task": "할 일", "due": "기한"}]
}
규칙: 한국어로 쓰고, 메모에 없는 내용은 지어내지 마. 담당자나 기한이 없으면 "미정"이라고 써.
기한은 YYYY-MM-DD 형식으로 써. 연도가 없으면 오늘 이후에 가장 가까운 날짜로 계산해."""


# 화면 색 : 흰 바탕 + 파스텔 노랑
THEME = gr.themes.Soft(primary_hue="yellow", neutral_hue="stone").set(
    body_background_fill="#ffffff",
    block_label_background_fill="#fff3bf",
    block_label_text_color="#5c4a00",
    block_title_background_fill="#fff3bf",
    block_title_text_color="#5c4a00",
    button_primary_background_fill="#ffe785",
    button_primary_background_fill_hover="#ffdd57",
    button_primary_text_color="#4a3b00",
    button_secondary_background_fill="#fff3bf",
    button_secondary_background_fill_hover="#ffe999",
    button_secondary_text_color="#4a3b00",
    button_cancel_background_fill="#fff3bf",        # 삭제 버튼도 노랑
    button_cancel_background_fill_hover="#ffe999",
    button_cancel_text_color="#4a3b00",
    checkbox_background_color_selected="#f2c200",
    checkbox_border_color_selected="#f2c200",
)

# 화면이 열릴 때 실행하는 자바스크립트
# 1) 컴퓨터가 어두운 모드여도 밝게  2) 날짜를 누르면 그날 일정을 달력 아래에 표시
PAGE_JS = """() => {
  document.querySelectorAll('.dark').forEach(e => e.classList.remove('dark'));
  document.addEventListener('click', event => {
    const cell = event.target.closest('.day');
    if (!cell) return;
    document.querySelectorAll('.day.picked').forEach(c => c.classList.remove('picked'));
    cell.classList.add('picked');
    const box = document.getElementById('day-detail');
    box.textContent = '🗓️ ' + cell.dataset.date + '\\n' + (cell.dataset.events || '일정이 없어요 🌼');
  });
}"""


# 귀엽고 둥근 모양
CSS = """
.gradio-container { width: 100% !important; max-width: 1100px !important; margin: 0 auto !important; }
.block, .form { border-radius: 16px !important; }
button { border-radius: 999px !important; }
.upcoming { background:#fffbe6; border:1.5px solid #ffe785; border-radius:16px; padding:10px 14px; color:#4a3b00; }
.item { margin-top:6px; }
.pill { background:#fff3bf; border-radius:999px; padding:2px 10px; }
.month { text-align:center; font-weight:600; margin:10px 0 6px; color:#4a3b00; }
.grid { display:grid; grid-template-columns:repeat(7, minmax(0, 1fr)); gap:4px; text-align:center; color:#4a3b00; }
.week { color:#a08c30; }
.day { padding:6px 0; border-radius:10px; cursor:pointer; }
.picked { outline:2px solid #e0a800; }
#day-detail { white-space:pre-line; border:1.5px dashed #f2d65c; border-radius:14px; padding:8px 14px; margin-top:8px; color:#4a3b00; }
.busy { background:#fff3bf; }
.today { background:#ffe785; font-weight:700; }
.dot { color:#e0a800; font-size:8px; vertical-align:middle; }
"""


def load_schedule():
    if not os.path.exists(SCHEDULE_FILE):
        return []
    with open(SCHEDULE_FILE, encoding="utf-8") as f:
        return json.load(f)


def add_events(new_events):
    # 날짜가 범위 안인 일정만 저장. 돌려주는 값 : 추가한 일정의 날짜 목록, 제외한 개수
    schedule = load_schedule()
    added, skipped = [], 0
    for event in new_events:
        try:
            day = date.fromisoformat(str(event["date"]).strip())
        except ValueError:
            skipped += 1          # "미정"처럼 날짜가 아닌 경우
            continue
        if not date.today() <= day <= LAST_DAY:
            skipped += 1
            continue
        event["date"] = day.isoformat()
        if event not in schedule:   # 똑같은 일정은 두 번 넣지 않음
            schedule.append(event)
            added.append(event["date"])
    save_schedule(schedule)
    return added, skipped


def save_schedule(schedule):
    with open(SCHEDULE_FILE, "w", encoding="utf-8") as f:
        json.dump(schedule, f, ensure_ascii=False, indent=2)


def to_choice(event):
    # 체크 목록 한 줄 : (화면에 보이는 글자, 실제 값)
    owner = f" ({event['owner']})" if event["owner"] not in ("", "미정") else ""
    return f"{event['date']}  {event['task']}{owner}", json.dumps(event, ensure_ascii=False)


def delete_choices(month):
    # 보고 있는 달의 일정만 날짜순으로 보여줌
    events = sorted(load_schedule(), key=lambda e: e["date"])
    return gr.update(choices=[to_choice(e) for e in events if e["date"].startswith(month)], value=[])


def delete_selected(picked, month):
    # 체크한 일정을 삭제. 돌려주는 값 : 캘린더
    if not picked:
        gr.Warning("삭제할 일정을 먼저 체크해 주세요.")
        return draw_calendar(month)
    targets = [json.loads(p) for p in picked]
    save_schedule([e for e in load_schedule() if e not in targets])
    gr.Info(f"{len(targets)}건을 삭제했습니다.")
    return draw_calendar(month)


def draw_upcoming(schedule):
    # 오늘부터 7일 안의 일정을 날짜순으로 보여주는 상자
    items = ""
    for event in sorted(schedule, key=lambda e: e["date"]):
        left = (date.fromisoformat(event["date"]) - date.today()).days   # 남은 날 수
        if 0 <= left <= 7:
            when = "오늘" if left == 0 else f"{left}일 후"
            owner = f" · {event['owner']}" if event["owner"] not in ("", "미정") else ""
            items += (f"<div class='item'><span class='pill'>{when}</span> "
                      f"{html.escape(event['task'] + owner)}</div>")
    items = items or "<div class='item'>7일 안에는 일정이 없어요 🌼</div>"
    return f"<div class='upcoming'><b>🔔 다가오는 일정</b>{items}</div>"


def draw_calendar(month):
    # 선택한 달을 작은 달력으로 그리기 (일정이 있는 날은 노란 점, 마우스를 올리면 내용 표시)
    year, mon = map(int, month.split("-"))
    schedule = load_schedule()

    cells = "".join(f"<div class='week'>{d}</div>" for d in "일월화수목금토")
    for week in calendar.Calendar(firstweekday=6).monthdayscalendar(year, mon):
        for day in week:
            if day == 0:   # 이번 달이 아닌 칸
                cells += "<div></div>"
                continue
            today = date(year, mon, day)
            events = [e for e in schedule if e["date"] == today.isoformat()]
            names = [e["task"] for e in events]
            detail = "\n".join(   # 날짜를 눌렀을 때 보여줄 내용
                "• " + e["task"] + (f" ({e['owner']})" if e["owner"] not in ("", "미정") else "") for e in events)
            style = "day" + (" busy" if names else "") + (" today" if today == date.today() else "")
            dot = " <span class='dot'>●</span>" if names else ""
            cells += (f"<div class='{style}' title='{html.escape(', '.join(names))}' data-date='{today}' "
                      f"data-events='{html.escape(detail)}'>{day}{dot}</div>")

    title = f"<div class='month'>📅 {year}년 {mon}월</div>"
    hint = "<div id='day-detail'>날짜를 누르면 그날 일정이 보여요 👆</div>"
    return f"{draw_upcoming(schedule)}{title}<div class='grid'>{cells}</div>{hint}"


def move_month(month, step):
    # ◀ ▶ 버튼 : 앞뒤 달로 이동 (처음과 끝에서는 멈춤)
    index = MONTHS.index(month) + step
    return MONTHS[max(0, min(index, len(MONTHS) - 1))]


def read_file(path):
    # 파일을 지우면 path가 없음 → 입력 칸을 그대로 둠
    if not path:
        return gr.update()
    # utf-8로 먼저 읽고, 안 되면 윈도우 한글 방식(cp949)으로 읽기
    for encoding in ("utf-8-sig", "cp949"):
        try:
            with open(path, encoding=encoding) as f:
                return f.read()
        except UnicodeDecodeError:
            pass
    gr.Warning("파일을 읽을 수 없습니다. UTF-8 형식의 txt 파일을 올려 주세요.")
    return gr.update()


def organize(memo, month):
    # 돌려주는 값 : 요약, 결정 사항, 할 일 표, 보여줄 달, 캘린더
    empty_table = [["", "", ""]]
    same = (month, draw_calendar(month))   # 캘린더는 그대로
    # 빈 입력이면 서버에 요청하지 않음
    if not memo.strip():
        return "회의 메모를 먼저 입력해 주세요.", "", empty_table, *same

    try:
        role = ROLE + f"\n오늘 날짜: {date.today()} ({'월화수목금토일'[date.today().weekday()]}요일)"
        answer = ask_role(role, memo)
    except Exception as e:
        return f"요청에 실패했습니다. 잠시 후 다시 시도해 주세요. ({type(e).__name__})", "", empty_table, *same

    try:
        # 답변에서 { } 부분만 잘라 JSON으로 읽기
        data = json.loads(answer[answer.find("{"):answer.rfind("}") + 1])
        summary = "\n".join(data["summary"])
        decisions = "\n".join(f"- {d}" for d in data["decisions"]) or "결정 사항 없음"
        table = [[str(t["task"]), str(t["owner"]), str(t["due"])] for t in data["todos"]]
    except (ValueError, KeyError, TypeError):
        # 형식이 깨지면 답변 원문을 그대로 보여줌
        return answer, "", empty_table, *same

    # 할 일을 캘린더에 바로 추가
    added, skipped = add_events([{"date": due, "task": task, "owner": owner} for task, owner, due in table])
    message = f"캘린더에 {len(added)}건을 추가했습니다."
    if skipped:
        message += f" 날짜가 없거나 범위 밖인 {skipped}건은 넣지 않았습니다."
    gr.Info(message)
    if added:
        month = min(added)[:7]   # 추가한 일정이 있는 달을 보여줌

    return summary, decisions, table or empty_table, month, draw_calendar(month)


def add_manual(day, task, owner, month):
    # 직접 입력한 일정 추가. 돌려주는 값 : 할 일 칸, 보여줄 달, 캘린더
    day = str(day or "")[:10]   # 선택한 값에서 날짜 부분만 사용
    if not task.strip():
        gr.Warning("할 일을 입력해 주세요.")
        return task, month, draw_calendar(month)

    added, skipped = add_events([{"date": day, "task": task.strip(), "owner": owner.strip()}])
    if skipped:
        gr.Warning(f"날짜는 {date.today()}부터 {LAST_DAY}까지, 선택해 주세요.")
        return task, month, draw_calendar(month)

    gr.Info("캘린더에 추가했습니다." if added else "이미 있는 일정입니다.")
    month = day[:7] if not added else added[0][:7]
    return "", month, draw_calendar(month)


# 화면 구성 : 왼쪽은 메모와 결과, 오른쪽은 일정 (한눈에 보이게 두 칸)
with gr.Blocks(title="AI 회의록 비서") as app:
    gr.Markdown(f"## 😊 AI 회의록 비서  ·  {date.today().month}월 {date.today().day}일")
    with gr.Row():
        with gr.Column():
            memo_box = gr.Textbox(label="✏️ 회의 메모", lines=4, max_lines=8, placeholder="회의 메모를 붙여넣어 주세요")
            file_box = gr.File(label="📎 txt 파일", file_types=[".txt"], type="filepath", height=140)
            button = gr.Button("✨ 정리하기", variant="primary")
            with gr.Tabs():
                with gr.Tab("📝 요약"):
                    summary_box = gr.Textbox(show_label=False, lines=4, placeholder="3문장 요약이 여기에 나와요")
                with gr.Tab("✅ 결정 사항"):
                    decision_box = gr.Textbox(show_label=False, lines=4, placeholder="결정 사항이 여기에 나와요")
                with gr.Tab("📋 할 일"):
                    todo_table = gr.Dataframe(headers=["할 일", "담당자", "기한"], interactive=False, wrap=True)
        with gr.Column():
            with gr.Row():
                prev_button = gr.Button("◀", min_width=50, scale=0)
                month_box = gr.Dropdown(show_label=False, choices=MONTHS, value=MONTHS[0], container=False, scale=1)
                next_button = gr.Button("▶", min_width=50, scale=0)
            calendar_view = gr.HTML()
            with gr.Accordion("➕ 일정 추가", open=False):
                day_box = gr.DateTime(label="날짜 (달력 아이콘으로 선택)", value=date.today().isoformat(),
                                      include_time=False, type="string")
                task_box = gr.Textbox(label="할 일")
                owner_box = gr.Textbox(label="담당자 (선택)")
                add_button = gr.Button("추가하기", variant="primary")
            with gr.Accordion("🗑️ 일정 삭제", open=False):
                delete_box = gr.CheckboxGroup(label="삭제할 일정 (보고 있는 달)", choices=[])
                delete_button = gr.Button("선택한 일정 삭제", variant="stop")

    prev_button.click(lambda m: move_month(m, -1), inputs=month_box, outputs=month_box)
    next_button.click(lambda m: move_month(m, 1), inputs=month_box, outputs=month_box)
    file_box.change(read_file, inputs=file_box, outputs=memo_box)   # 파일 내용 → 메모 칸
    button.click(organize, inputs=[memo_box, month_box],
                 outputs=[summary_box, decision_box, todo_table, month_box, calendar_view]
                 ).then(delete_choices, inputs=month_box, outputs=delete_box)
    # .then : 일정이 바뀐 뒤 삭제 목록도 새로 고침
    add_button.click(add_manual, inputs=[day_box, task_box, owner_box, month_box],
                     outputs=[task_box, month_box, calendar_view]).then(delete_choices, inputs=month_box, outputs=delete_box)
    delete_button.click(delete_selected, inputs=[delete_box, month_box],
                        outputs=calendar_view).then(delete_choices, inputs=month_box, outputs=delete_box)
    month_box.change(draw_calendar, inputs=month_box, outputs=calendar_view)
    month_box.change(delete_choices, inputs=month_box, outputs=delete_box)   # 달을 바꾸면 삭제 목록도 변경
    app.load(draw_calendar, inputs=month_box, outputs=calendar_view)   # 화면을 열면 캘린더 표시
    app.load(delete_choices, inputs=month_box, outputs=delete_box)

app.launch(inbrowser=True, theme=THEME, css=CSS, js=PAGE_JS)   # 브라우저 자동으로 열기
