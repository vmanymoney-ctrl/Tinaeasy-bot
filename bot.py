#!/usr/bin/env python3
"""Tina.easy / Маршрут «Енергія» — questionnaire v2 (test candidate).

Uses python-telegram-bot 21.3 and the existing Northflank environment variables.
The live v1 repository/deployment is intentionally not modified.
"""

import html
import logging
import os
import re
from typing import Any

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import TelegramError
from telegram.ext import (
    Application, ApplicationHandlerStop, CallbackQueryHandler,
    CommandHandler, ContextTypes, MessageHandler, filters,
)

BOT_TOKEN = os.getenv('BOT_TOKEN', '')
ADMIN_CHAT_ID = os.getenv('ADMIN_CHAT_ID', '')
PDF_PATH = os.getenv('PDF_PATH', 'Gift.pdf')
VIDEO_NOTE_1 = os.getenv('VIDEO_NOTE_1', '')
VIDEO_NOTE_2 = os.getenv('VIDEO_NOTE_2', '')
VOICE_AFTER_Q1 = os.getenv('VOICE_AFTER_Q1', '')
VOICE_AFTER_Q3 = os.getenv('VOICE_AFTER_Q3', '')

logging.basicConfig(format='%(asctime)s %(levelname)s %(message)s', level=logging.INFO)
log = logging.getLogger(__name__)

# «multi»: кілька варіантів; «single»: один варіант; «text»: власний текст.
# «Інше» завжди останнє, якщо питання підтримує власну відповідь.
QUESTIONS: dict[str, dict[str, Any]] = {
    'q1': {
        'title': 'Що тебе зараз турбує?', 'type': 'multi',
        'options': [
            'Постійна втома, важко прокидатися', 'Зайва вага, яка «стоїть»',
            'Травлення (здуття, важкість, закрепи)', 'Шкіра, волосся або нігті',
            'Гормони, ПМС, зниження лібідо', 'Головний біль, запаморочення, тиск',
            'Тяга до солодкого або перекусів', 'Набряки', 'Часті застуди',
            'Біль у суглобах', 'Проблеми з концентрацією та пам’яттю',
            'Тривожність і дратівливість',
            'Нічого конкретного, хочу підтримати організм', 'Інше',
        ],
    },
    'skin': {
        'title': 'Що саме тебе турбує у стані шкіри, волосся або нігтів?',
        'type': 'multi', 'options': [
            'Сильне випадіння або порідіння волосся', 'Сухість та ламкість волосся',
            'Лупа, свербіж шкіри голови', 'Ламкість та розшарування нігтів',
            'Сухість та лущення шкіри', 'Акне, висипання, запалення',
            'Пігментація', 'Почервоніння та чутливість шкіри',
            'Екзема, псоріаз, дерматит', 'Алергічні реакції на шкірі', 'Інше',
        ],
    },
    'q2': {
        'title': 'Як давно ти помічаєш ці симптоми?', 'type': 'single',
        'options': ['До 1 місяця', 'Від 1 до 6 місяців', 'Більше 6 місяців', 'Уже кілька років'],
    },
    'q3': {
        'title': 'Який зараз твій звичний ритм життя?', 'type': 'multi',
        'options': [
            'Стабільний графік, є час на себе', 'Багато роботи, мало часу на себе',
            'Постійний стрес і навантаження', 'Робота майже без вихідних',
            'Маленькі діти / догляд за родиною',
        ],
    },
    'q4': {
        'title': 'А як щодо твоєї активності?', 'type': 'single',
        'options': [
            'Рухаюсь мало, сидяча робота',
            'Регулярна фізична активність (зал / тренування)',
            'Багато рухаюсь без тренувань (7 000+ кроків)',
            'Професійно займаюсь спортом',
        ],
    },
    'q5': {
        'title': 'Як ти спиш і почуваєшся після пробудження?', 'type': 'multi',
        'options': [
            'Добре сплю та прокидаюся з силами', 'Важко засинаю',
            'Часто прокидаюся вночі', 'Не висипаюся через нестачу часу',
            'Прокидаюся втомленою, навіть якщо спала достатньо', 'Інше',
        ],
    },
    'q6': {
        'title': 'Чи є ще щось, про що мені важливо знати?', 'type': 'text',
        'hint': 'Можеш коротко дописати важливу інформацію або обрати «Нічого додати».',
    },
    'q7': {
        'title': 'Якого результату ти хочеш досягти?', 'type': 'multi',
        'options': [
            'Відчути більше енергії', 'Безпечно знижувати вагу',
            'Покращити роботу травлення', 'Зменшити набряки',
            'Покращити стан шкіри, волосся або нігтів',
            'Підтримати імунітет та зміцнити організм',
            'Сповільнити вікові зміни (Anti-Age)',
            'Покращити загальне самопочуття', 'Інше',
        ],
    },
    'q8': {
        'title': 'Чи є зараз стани або захворювання, які важливо врахувати?',
        'type': 'multi', 'options': [
            'Вагітність', 'Лактація', 'Діабет',
            'Захворювання щитоподібної залози', 'Гіпертонія',
            'Алергії та непереносимість', 'Захворювання шлунково-кишкового тракту',
            'Захворювання печінки або жовчного міхура', 'Захворювання нирок',
            'Анемія', 'Перименопауза або менопауза', 'Інше',
            'Нічого з переліченого',
        ],
        'exclusive': 'Нічого з переліченого',
    },
    'q9': {
        'title': 'Чи приймаєш ти зараз вітаміни, дієтичні добавки або лікарські препарати?',
        'type': 'single', 'options': [
            'Вітаміни / добавки', 'Лікарські препарати', 'І те, й інше', 'Нічого',
            'Пропустити',
        ],
    },
    'q10': {
        'title': 'Чи маєш ти результати аналізів за останні 6 місяців?',
        'type': 'single', 'options': [
            'Так, хочу прикріпити результати', 'Так, але надішлю пізніше',
            'Немає актуальних аналізів', 'Пропустити',
        ],
    },
}

ORDER = ['q1', 'skin', 'q2', 'q3', 'q4', 'q5', 'q6', 'q7', 'q8', 'q9', 'q10']
MAIN_COUNT = 10
MAX_ATTACHMENTS = 12


def escape(value: Any) -> str:
    return html.escape(str(value), quote=False) if value is not None else '—'


def user_state(ctx):
    return ctx.user_data


def selected_has_skin(state: dict) -> bool:
    return 'Шкіра, волосся або нігті' in state.get('answers', {}).get('q1', [])


def should_show(key: str, state: dict) -> bool:
    return key != 'skin' or selected_has_skin(state)


def next_key(after: str, state: dict) -> str | None:
    pos = ORDER.index(after)
    for key in ORDER[pos + 1:]:
        if should_show(key, state):
            return key
    return None


def question_number(key: str) -> str:
    return 'додаткове' if key == 'skin' else f'{int(key[1:])} / {MAIN_COUNT}'


def question_text(key: str, state: dict, finished: bool = False) -> str:
    cfg = QUESTIONS[key]
    label = 'Додаткове питання' if key == 'skin' else f'Питання {question_number(key)}'
    instruction = ''
    if cfg['type'] == 'multi':
        instruction = '\n<i>Можна обрати кілька варіантів.</i>'
    elif cfg['type'] == 'text':
        instruction = '\n<i>' + escape(cfg['hint']) + '</i>'
    if key == 'q10':
        instruction += ('\n\n<i>Це добровільно. Аналізи потрібні лише для уважнішого '
                        'розгляду твоєї ситуації, не для постановки діагнозу. '
                        'Фото та PDF надходитимуть мені в приватний чат, не публікуватимуться. '
                        'Можеш приховати ім’я й інші персональні дані на документах.</i>')
    current = state.get('answers', {}).get(key)
    own = state.get('other', {}).get(key)
    current_text = ''
    if current is not None and (finished or key in state.get('completed', set())):
        if cfg['type'] == 'text':
            current_text = '\n\n<b>Твоя відповідь:</b> ' + escape(current)
        if own:
            current_text += '\n\n<b>Уточнення:</b> ' + escape(own)
    return f'<b>{label}</b>\n\n{escape(cfg["title"])}{instruction}{current_text}'


def keyboard(key: str, selected: set[int] | None = None,
             *, mode: str = 'active') -> InlineKeyboardMarkup | None:
    cfg = QUESTIONS[key]
    options = cfg.get('options')
    if mode in ('closed', 'finished'):
        chosen = selected or set()
        rows = []
        if options:
            rows = [[InlineKeyboardButton(
                ('☑️ ' if i in chosen else '☐ ') + option,
                callback_data=f'view:{key}:{i}'
            )] for i, option in enumerate(options)]
        rows.append([InlineKeyboardButton(
            '✅ Анкету надіслано' if mode == 'finished' else '✏️ Змінити відповідь',
            callback_data='view:submitted' if mode == 'finished' else f'edit:{key}'
        )])
        return InlineKeyboardMarkup(rows)
    if cfg['type'] == 'text':
        return InlineKeyboardMarkup([[
            InlineKeyboardButton('Нічого додати', callback_data='textskip:q6')
        ]])
    selected = selected or set()
    prefix = 'draft' if mode == 'editing' else 'pick'
    buttons = [
        [InlineKeyboardButton(('☑️ ' if idx in selected else '☐ ') + opt,
                              callback_data=f'{prefix}:{key}:{idx}')]
        for idx, opt in enumerate(options)
    ]
    if cfg['type'] == 'multi':
        buttons.append([InlineKeyboardButton(
            '✅ Зберегти' if mode == 'editing' else '✅ Далі',
            callback_data=f'save:{key}' if mode == 'editing' else f'next:{key}'
        )])
    elif mode == 'editing':
        buttons.append([InlineKeyboardButton('✅ Зберегти', callback_data=f'save:{key}')])
    return InlineKeyboardMarkup(buttons)


def selected_indexes(key: str, state: dict) -> set[int]:
    answer = state.get('answers', {}).get(key)
    opts = QUESTIONS[key].get('options', [])
    if isinstance(answer, list):
        return {i for i, opt in enumerate(opts) if opt in answer}
    if isinstance(answer, str) and answer in opts:
        return {opts.index(answer)}
    return set()


async def reliable_video(bot, chat_id, file_id, alternative):
    if file_id:
        try:
            await bot.send_video_note(chat_id, video_note=file_id)
            return
        except TelegramError as exc:
            log.warning('video_note unavailable; text fallback: %s', exc)
    await bot.send_message(chat_id, escape(alternative), parse_mode='HTML')


async def reliable_voice(bot, chat_id, file_id, alternative):
    if file_id:
        try:
            await bot.send_voice(chat_id, voice=file_id)
            return
        except TelegramError as exc:
            log.warning('voice unavailable; text fallback: %s', exc)
    await bot.send_message(chat_id, escape(alternative), parse_mode='HTML')


async def render_completed(ctx, key: str):
    state = user_state(ctx)
    mid = state.get('messages', {}).get(key)
    if mid is None:
        return
    mode = 'finished' if state.get('submitted') else 'closed'
    choices = selected_indexes(key, state)
    try:
        await ctx.bot.edit_message_text(
            chat_id=state['chat_id'], message_id=mid,
            text=question_text(key, state, finished=True),
            parse_mode='HTML', reply_markup=keyboard(key, choices, mode=mode),
        )
    except TelegramError as exc:
        log.warning('render_completed %s: %s', key, exc)


async def show_question(ctx, key: str):
    state = user_state(ctx)
    state['current'] = key
    state['phase'] = 'question'
    state['choices'] = set()
    options = QUESTIONS[key].get('options')
    kb = keyboard(key, state['choices']) if options or key == 'q6' else None
    msg = await ctx.bot.send_message(
        state['chat_id'], question_text(key, state), parse_mode='HTML',
        reply_markup=kb,
    )
    state.setdefault('messages', {})[key] = msg.message_id


async def maybe_advance(ctx, old_key: str):
    state = user_state(ctx)
    # Editing Q9/Q10 attachments never sends the same subsequent question twice.
    if state.get('resume_upload') and old_key in ('q9', 'q10'):
        resume = state.pop('resume_upload')
        state['phase'] = resume['phase']
        state['current'] = resume['current']
        state['choices'] = resume['choices']
        await ctx.bot.send_message(state['chat_id'], '✅ Додаткові матеріали збережено.')
        return
    # A conditional detail question inserted because an earlier Q1 was edited.
    if old_key == 'skin' and state.get('resume_after_skin'):
        state['current'] = state.pop('resume_after_skin')
        state['phase'] = state.pop('resume_phase', 'question')
        state['choices'] = state.pop('resume_choices', set())
        await ctx.bot.send_message(state['chat_id'],
                                   '✅ Уточнення збережено. Можеш продовжити там, де зупинилася.')
        return
    if old_key == 'q1':
        await reliable_voice(ctx.bot, state['chat_id'], VOICE_AFTER_Q1,
                             'Дякую. Тепер хочу зрозуміти, як давно це триває.')
    if old_key == 'q3':
        await reliable_voice(ctx.bot, state['chat_id'], VOICE_AFTER_Q3,
                             'Дякую. Залишилося ще кілька запитань.')
    following = next_key(old_key, state)
    if following:
        await show_question(ctx, following)
    else:
        await show_review(ctx)


async def close_question(ctx, key: str, answer: Any):
    state = user_state(ctx)
    state.setdefault('answers', {})[key] = answer
    state.setdefault('completed', set()).add(key)
    await render_completed(ctx, key)
    if key == 'q9' and answer not in ('Нічого', 'Пропустити'):
        state['phase'] = 'upload9'
        upload_msg = await ctx.bot.send_message(
            state['chat_id'],
            'За бажанням напиши назви й дозування препаратів або добавок. '
            'Можеш також надіслати фото упаковок. '
            'Коли завершиш, натисни «Далі».',
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton('✅ Далі', callback_data='uploads:done:9')
            ]]),
        )
        state['upload_prompt_id'] = upload_msg.message_id
        state['upload_button_ids'] = {upload_msg.message_id}
        return
    if key == 'q10' and answer == 'Так, хочу прикріпити результати':
        state['phase'] = 'upload10'
        upload_msg = await ctx.bot.send_message(
            state['chat_id'],
            'Надішли фото або PDF з результатами. Можна кілька файлів. '
            'За бажанням приховай особисті дані. Коли завершиш, натисни «Далі».',
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton('✅ Далі', callback_data='uploads:done:10')
            ]]),
        )
        state['upload_prompt_id'] = upload_msg.message_id
        state['upload_button_ids'] = {upload_msg.message_id}
        return
    await maybe_advance(ctx, key)


async def show_review(ctx):
    state = user_state(ctx)
    state['current'] = '_review'
    state['phase'] = 'review'
    review_msg = await ctx.bot.send_message(
        state['chat_id'],
        '<b>Анкету заповнено.</b>\n\n'
        'Перед надсиланням можеш прокрутити чат угору й змінити будь-яку відповідь. '
        'Перевір усе та натисни кнопку нижче. Лише після цього анкета надійде мені.',
        parse_mode='HTML',
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton('✅ Надіслати анкету', callback_data='submit')
        ]]),
    )
    state['review_message_id'] = review_msg.message_id


async def prompt_other(ctx, key: str, *, edit: bool):
    state = user_state(ctx)
    state['phase'] = 'edit_other' if edit else 'other'
    state['other_key'] = key
    old = state.get('other', {}).get(key) if edit else None
    choice = ('Залишити попереднє уточнення' if old else 'Пропустити уточнення')
    prompt = ('Твоє попереднє уточнення: ' + old + '\n\n' if old else '')
    other_msg = await ctx.bot.send_message(
        state['chat_id'], prompt + 'Напиши уточнення одним повідомленням або натисни кнопку нижче.',
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton(choice, callback_data='other:keep' if old else 'other:skip')
        ]]),
    )
    state['other_prompt_id'] = other_msg.message_id


def pending_other(key: str, selected: set[int], state: dict) -> bool:
    opts = QUESTIONS[key].get('options', [])
    return ('Інше' in [opts[i] for i in selected]
            and not state.get('other', {}).get(key))


async def finish_selection(ctx, key: str):
    state = user_state(ctx)
    cfg = QUESTIONS[key]
    chosen = set(state.get('choices', set()))
    if not chosen:
        await ctx.bot.send_message(state['chat_id'], 'Обери хоча б один варіант.')
        return
    if cfg['type'] == 'multi':
        answer = [cfg['options'][i] for i in sorted(chosen)]
    else:
        answer = cfg['options'][min(chosen)]
    state['answers'][key] = answer
    if pending_other(key, chosen, state):
        await prompt_other(ctx, key, edit=False)
    else:
        await close_question(ctx, key, answer)


async def begin_edit(ctx, key: str):
    state = user_state(ctx)
    if state.get('submitted') or key not in state.get('completed', set()):
        return
    if state.get('editing'):
        await ctx.bot.send_message(state['chat_id'],
                                   'Спочатку збережи редагування попереднього питання.')
        return
    if QUESTIONS[key]['type'] == 'text':
        state['editing'] = {'key': key, 'text': True}
        state['phase_before_edit'] = state['phase']
        state['phase'] = 'edit_text'
        await ctx.bot.send_message(state['chat_id'],
                                   'Напиши нову відповідь на питання 6 одним повідомленням.')
        return
    state['editing'] = {'key': key, 'selected': selected_indexes(key, state)}
    state['phase_before_edit'] = state['phase']
    state['phase'] = 'editing'
    mid = state.get('messages', {}).get(key)
    try:
        await ctx.bot.edit_message_reply_markup(
            chat_id=state['chat_id'], message_id=mid,
            reply_markup=keyboard(key, state['editing']['selected'], mode='editing'),
        )
    except TelegramError as exc:
        state.pop('editing', None)
        state['phase'] = state.pop('phase_before_edit', 'question')
        log.warning('begin_edit failed: %s', exc)
        await ctx.bot.send_message(state['chat_id'], 'Не вдалося відкрити редагування. Спробуй ще раз.')


async def finalize_edit(ctx, key: str):
    state = user_state(ctx)
    edit = state.get('editing') or {}
    if edit.get('key') != key:
        return
    if edit.get('text'):
        pass
    else:
        cfg = QUESTIONS[key]
        indexes = sorted(edit['selected'])
        if not indexes:
            await ctx.bot.send_message(state['chat_id'], 'Обери хоча б один варіант.')
            return
        opts = cfg['options']
        state['answers'][key] = ([opts[i] for i in indexes] if cfg['type'] == 'multi'
                                 else opts[indexes[0]])
        if 'Інше' not in ([opts[i] for i in indexes]):
            state.setdefault('other', {}).pop(key, None)
        elif not edit.get('other_handled'):
            await prompt_other(ctx, key, edit=True)
            return
    state.pop('editing', None)
    if 'phase_before_edit' in state:
        state['phase'] = state.pop('phase_before_edit')
    await render_completed(ctx, key)
    if key == 'q9':
        if state['answers'][key] in ('Нічого', 'Пропустити'):
            state.pop('medicine_details', None)
            state['uploads9'] = []
        else:
            await prompt_upload_after_edit(ctx, '9')
            return
    if key == 'q10':
        if state['answers'][key] != 'Так, хочу прикріпити результати':
            state['uploads10'] = []
        else:
            await prompt_upload_after_edit(ctx, '10')
            return
    if key == 'q1':
        await reconcile_skin(ctx)
    else:
        await ctx.bot.send_message(state['chat_id'], '✅ Відповідь змінено й збережено.')


async def prompt_upload_after_edit(ctx, n: str):
    state = user_state(ctx)
    state['resume_upload'] = {
        'phase': state['phase'], 'current': state['current'],
        'choices': state.get('choices', set()).copy(),
    }
    state['phase'] = 'upload' + n
    note = ('За бажанням допиши назви та дозування, або надішли фото упаковок.'
            if n == '9' else
            'За бажанням додай фото або PDF результатів аналізів.')
    upload_msg = await ctx.bot.send_message(
        state['chat_id'], note,
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton('✅ Зберегти й повернутися',
                                 callback_data=f'uploads:done:{n}')
        ]]),
    )
    state['upload_prompt_id'] = upload_msg.message_id
    state['upload_button_ids'] = {upload_msg.message_id}


async def reconcile_skin(ctx):
    state = user_state(ctx)
    has_skin = selected_has_skin(state)
    old_skin = state.get('answers', {}).get('skin')
    if has_skin and not old_skin:
        state['resume_after_skin'] = state['current']
        state['resume_phase'] = state['phase']
        state['resume_choices'] = state.get('choices', set()).copy()
        await show_question(ctx, 'skin')
    elif not has_skin and old_skin:
        state['answers'].pop('skin', None)
        state.get('completed', set()).discard('skin')
        mid = state.get('messages', {}).get('skin')
        if mid:
            try:
                await ctx.bot.edit_message_text(
                    chat_id=state['chat_id'], message_id=mid,
                    text='Додаткове питання про шкіру, волосся та нігті скасовано.',
                    reply_markup=None)
            except TelegramError:
                pass
        await ctx.bot.send_message(state['chat_id'], '✅ Зміни збережено. Додаткове питання більше не потрібне.')
    else:
        await ctx.bot.send_message(state['chat_id'], '✅ Відповідь змінено й збережено.')


async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    state = user_state(ctx)
    state.clear()
    state.update({
        'chat_id': update.effective_chat.id,
        'user_id': update.effective_user.id,
        'username': update.effective_user.username or '',
        'answers': {}, 'other': {}, 'completed': set(),
        'messages': {}, 'uploads9': [], 'uploads10': [],
        'phase': 'intro', 'submitted': False, 'gift_sent': False,
    })
    await reliable_video(ctx.bot, state['chat_id'], VIDEO_NOTE_1,
                         'Привіт. Я Валентина. Дуже рада, що ти тут.')
    intro_msg = await update.message.reply_text(
        'Перед тим як рекомендувати будь-яку програму відновлення, '
        'мені важливо трохи зрозуміти твій стан.\n\n'
        'Я підготувала коротку анкету. Після завершення я особисто '
        'перегляну відповіді та підберу доречний наступний крок.',
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton('🌿 Почати', callback_data='intro:go')
        ]]),
    )
    state['intro_message_id'] = intro_msg.message_id


async def show_name(ctx):
    state = user_state(ctx)
    state['phase'] = 'name'
    msg = await ctx.bot.send_message(state['chat_id'],
        'А як звуть тебе? І скільки тобі років?\n\nНаприклад: Марія, 32')
    state['messages']['name'] = msg.message_id


async def handle_name(update: Update, ctx):
    state = user_state(ctx)
    response = update.message.text.strip()
    ages = re.findall(r'(?<!\d)(\d{1,3})(?!\d)', response)
    if len(ages) != 1 or not 1 <= int(ages[0]) <= 110:
        await update.message.reply_text('Напиши, будь ласка, ім’я та вік. Наприклад: Марія, 32.')
        return
    age = int(ages[0])
    if age < 18:
        state['phase'] = 'underage'
        await update.message.reply_text(
            'Ця персональна анкета призначена для повнолітніх. '
            'Якщо тобі ще немає 18, з питань здоров’я звернися до батьків або лікаря.')
        return
    state['answers']['name'] = response
    pre_msg = await ctx.bot.send_message(
        state['chat_id'],
        'Я не працюю за шаблоном і не рекомендую однакові рішення всім.\n\n'
        'Кілька запитань допоможуть краще зрозуміти твою ситуацію.',
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton('Добре', callback_data='intro:q1')
        ]]),
    )
    state['pre_message_id'] = pre_msg.message_id
    state['phase'] = 'pre_questions'


def is_current_message(query, key: str, state: dict) -> bool:
    message = query.message
    return bool(message and message.message_id == state.get('messages', {}).get(key))


async def callbacks(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    data = q.data or ''
    state = user_state(ctx)
    await q.answer()
    if (data == 'intro:go' and state.get('phase') == 'intro'
            and q.message and q.message.message_id == state.get('intro_message_id')):
        await show_name(ctx)
        return
    if (data == 'intro:q1' and state.get('phase') == 'pre_questions'
            and q.message and q.message.message_id == state.get('pre_message_id')):
        await show_question(ctx, 'q1')
        return
    if not state or q.from_user.id != state.get('user_id'):
        return
    if data == 'gift':
        if (state.get('submitted') and not state.get('gift_sent')
                and q.message and q.message.message_id == state.get('gift_prompt_id')):
            await send_gift(ctx)
        return
    if state.get('submitted'):
        await q.answer('Анкету вже надіслано. Редагування закрито.', show_alert=True)
        return
    if data.startswith('edit:'):
        key = data.split(':')[1]
        if key in QUESTIONS and is_current_message(q, key, state):
            await begin_edit(ctx, key)
        return
    if data.startswith('draft:'):
        try:
            _, key, raw_index = data.split(':')
            index = int(raw_index)
            edit = state.get('editing') or {}
            if edit.get('key') != key or edit.get('text') or not is_current_message(q, key, state):
                return
            cfg = QUESTIONS[key]
            if not (0 <= index < len(cfg['options'])):
                return
            choices = edit['selected']
            toggle_index(choices, index, cfg)
            await q.edit_message_reply_markup(reply_markup=keyboard(key, choices, mode='editing'))
        except (ValueError, KeyError, IndexError):
            log.warning('Invalid draft callback %s', data)
        return
    if data.startswith('save:'):
        key = data.split(':')[1]
        if key in QUESTIONS and is_current_message(q, key, state):
            await finalize_edit(ctx, key)
        return
    if (data in ('other:skip', 'other:keep')
            and state.get('phase') in ('other', 'edit_other')
            and q.message and q.message.message_id == state.get('other_prompt_id')):
        await other_received(ctx, None if data == 'other:keep' else '')
        return
    if state.get('editing'):
        await q.answer('Спочатку збережи редагування.', show_alert=True)
        return
    if data.startswith('pick:') and state.get('phase') == 'question':
        try:
            _, key, raw_index = data.split(':')
            index = int(raw_index)
            if key != state.get('current') or not is_current_message(q, key, state):
                return
            cfg = QUESTIONS[key]
            if not (0 <= index < len(cfg.get('options', []))):
                return
            choices = state['choices']
            toggle_index(choices, index, cfg)
            if cfg['type'] == 'single':
                await finish_selection(ctx, key)
            else:
                await q.edit_message_reply_markup(reply_markup=keyboard(key, choices))
        except (ValueError, IndexError, KeyError):
            log.warning('Invalid pick callback %s', data)
        return
    if data.startswith('next:') and state.get('phase') == 'question':
        key = data.split(':')[1]
        if (key == state.get('current') and is_current_message(q, key, state)
                and QUESTIONS[key]['type'] == 'multi'):
            await finish_selection(ctx, key)
        return
    if (data == 'textskip:q6' and state.get('phase') == 'question'
            and state.get('current') == 'q6' and is_current_message(q, 'q6', state)):
        await close_question(ctx, 'q6', 'Нічого додати')
        return
    if data.startswith('uploads:done:'):
        n = data.rsplit(':', 1)[1]
        if (state.get('phase') == 'upload' + n
                and q.message and q.message.message_id in state.get('upload_button_ids', set())):
            await maybe_advance(ctx, 'q' + n)
        return
    if (data == 'submit' and state.get('phase') == 'review'
            and q.message and q.message.message_id == state.get('review_message_id')):
        await submit(ctx)
        return


def toggle_index(choices: set[int], index: int, cfg: dict):
    options = cfg['options']
    if cfg['type'] == 'single':
        choices.clear()
        choices.add(index)
        return
    if index in choices:
        choices.remove(index)
        return
    exclusive = cfg.get('exclusive')
    if exclusive:
        excluded = options.index(exclusive)
        if index == excluded:
            choices.clear()
        else:
            choices.discard(excluded)
    choices.add(index)


async def other_received(ctx, value: str | None):
    state = user_state(ctx)
    key = state.pop('other_key')
    edit = state.get('phase') == 'edit_other'
    if value is not None:
        if value.strip():
            state.setdefault('other', {})[key] = value.strip()
        else:
            state.setdefault('other', {}).pop(key, None)
    if edit:
        state['editing']['other_handled'] = True
        await finalize_edit(ctx, key)
    else:
        await close_question(ctx, key, state['answers'][key])


async def forward_late_labs(update: Update, ctx):
    """Allow promised Q10 results to be sent later without reopening the form."""
    state = user_state(ctx)
    if state['answers'].get('q10') != 'Так, але надішлю пізніше':
        return
    msg = update.message
    count = state.get('late_labs_count', 0)
    if count >= MAX_ATTACHMENTS:
        await msg.reply_text('Дякую, матеріали отримано. Для додаткових файлів напиши мені особисто.')
        return
    try:
        caption = f'Результати аналізів після анкети. ID: {state["user_id"]}'
        if msg.photo:
            await ctx.bot.send_photo(int(ADMIN_CHAT_ID), msg.photo[-1].file_id, caption=caption)
        elif msg.document and msg.document.mime_type == 'application/pdf':
            await ctx.bot.send_document(int(ADMIN_CHAT_ID), msg.document.file_id, caption=caption)
        else:
            await msg.reply_text('Можеш надіслати результати аналізів фотографією або PDF.')
            return
    except (TelegramError, ValueError) as exc:
        log.error('Late lab forwarding failed: %s', exc)
        await msg.reply_text('Не вдалося доставити файл. Спробуй ще раз.')
        return
    state['late_labs_count'] = count + 1
    await msg.reply_text('✅ Результат аналізу отримано.')


async def incoming(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    state = user_state(ctx)
    if not state or state.get('chat_id') != update.effective_chat.id:
        return
    if state.get('submitted'):
        await forward_late_labs(update, ctx)
        return
    if state.get('phase') == 'underage':
        return
    msg = update.message
    text = msg.text.strip() if msg.text else ''
    phase = state.get('phase')
    if phase == 'name' and text:
        await handle_name(update, ctx)
        return
    if phase in ('other', 'edit_other'):
        if len(text) > 1200:
            await msg.reply_text('Скороти, будь ласка, уточнення до 1200 символів.')
            return
        if not text:
            await msg.reply_text('Напиши, будь ласка, уточнення текстом або натисни «Пропустити».')
            return
        await other_received(ctx, text)
        return
    if phase == 'edit_text':
        if len(text) > 1200:
            await msg.reply_text('Скороти, будь ласка, відповідь до 1200 символів.')
            return
        if not text:
            await msg.reply_text('Напиши нову відповідь текстом.')
            return
        key = state['editing']['key']
        state['answers'][key] = text
        await finalize_edit(ctx, key)
        return
    if phase == 'question' and state.get('current') == 'q6' and text:
        if len(text) > 1200:
            await msg.reply_text('Скороти, будь ласка, відповідь до 1200 символів.')
            return
        await close_question(ctx, 'q6', text)
        return
    if phase in ('upload9', 'upload10'):
        n = phase[-1] if phase == 'upload9' else '10'
        target = 'uploads' + n
        collected = state[target]
        if msg.photo:
            if len(collected) >= MAX_ATTACHMENTS:
                await msg.reply_text('Досягнуто ліміту файлів. Натисни «Далі».')
                return
            collected.append({'type': 'photo', 'file_id': msg.photo[-1].file_id})
        elif msg.document:
            if n == '10' and msg.document.mime_type != 'application/pdf':
                await msg.reply_text('Для аналізів можна надсилати фото або PDF.')
                return
            if len(collected) >= MAX_ATTACHMENTS:
                await msg.reply_text('Досягнуто ліміту файлів. Натисни «Далі».')
                return
            collected.append({'type': 'document', 'file_id': msg.document.file_id})
        elif text and n == '9':
            if len(text) > 1200:
                await msg.reply_text('Скороти, будь ласка, повідомлення до 1200 символів.')
                return
            state.setdefault('medicine_details', []).append(text)
        else:
            await msg.reply_text('Надішли фото або PDF чи натисни «Далі».')
            return
        notice = await msg.reply_text(
            '✅ Додано. Можеш надіслати ще або натиснути «Далі».',
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton('✅ Далі', callback_data=f'uploads:done:{n}')
            ]]),
        )
        state.setdefault('upload_button_ids', set()).add(notice.message_id)
        return


def split_html_line(value: str, limit: int) -> list[str]:
    """Split long HTML text without cutting Telegram entities or tags."""
    if not value:
        return ['']
    result = []
    pos = 0
    while pos < len(value):
        end = min(pos + limit, len(value))
        if end < len(value):
            section = value[pos:end]
            if section.rfind('&') > section.rfind(';'):
                end = pos + section.rfind('&')
            section = value[pos:end]
            if section.rfind('<') > section.rfind('>'):
                end = pos + section.rfind('<')
        if end <= pos:
            end = min(pos + limit, len(value))
        result.append(value[pos:end])
        pos = end
    return result


async def send_admin_questionnaire(ctx):
    state = user_state(ctx)
    lines = [
        '📋 <b>НОВА АНКЕТА</b>',
        f'👤 <b>Ім’я / вік:</b> {escape(state["answers"].get("name"))}',
        f'📲 <b>Telegram:</b> @{escape(state["username"])} | ID: '
        f'<code>{escape(state["user_id"])}</code>',
        '',
    ]
    for key in ORDER:
        if not should_show(key, state):
            continue
        answer = state['answers'].get(key)
        if answer is None:
            continue
        if isinstance(answer, list):
            answer_text = '\n'.join('• ' + escape(a) for a in answer)
        else:
            answer_text = escape(answer)
        lines.append(f'<b>{escape(QUESTIONS[key]["title"])}</b>\n{answer_text}')
        other = state.get('other', {}).get(key)
        if other:
            lines.append(f'Уточнення: {escape(other)}')
        if key == 'q9' and state.get('medicine_details'):
            lines.append('Назви / дози:\n' + '\n'.join(
                '• ' + escape(s) for s in state['medicine_details']))
        lines.append('')
    lines.append('💬 Щоб відповісти клієнту — Reply на це повідомлення.')
    segments = []
    chunk = ''
    for line in lines:
        # Split long user answers without dropping text or cutting Telegram HTML entities.
        for part in split_html_line(line, 3500):
            candidate = chunk + ('\n' if chunk else '') + part
            if len(candidate) > 3700 and chunk:
                segments.append(chunk)
                chunk = part
            else:
                chunk = candidate
    if chunk:
        segments.append(chunk)
    for index, segment in enumerate(segments):
        if index:
            segment = f'<b>Продовження анкети</b> ID: <code>{state["user_id"]}</code>\n' + segment
        await ctx.bot.send_message(int(ADMIN_CHAT_ID), segment, parse_mode='HTML')
    for n in ('9', '10'):
        for item in state.get('uploads' + n, []):
            if item['type'] == 'photo':
                await ctx.bot.send_photo(int(ADMIN_CHAT_ID), item['file_id'],
                                         caption=f'Додаток до анкети, питання {n}. ID: {state["user_id"]}')
            elif item['type'] == 'document':
                await ctx.bot.send_document(int(ADMIN_CHAT_ID), item['file_id'],
                                            caption=f'Додаток до анкети, питання {n}. ID: {state["user_id"]}')


async def submit(ctx):
    state = user_state(ctx)
    if state.get('submitted'):
        return
    # Q10 is the last mandatory step and skin details are conditional.
    if any(key not in state['completed'] for key in ORDER if should_show(key, state)):
        await ctx.bot.send_message(state['chat_id'],
                                   'Не всі питання заповнено. Перевір анкету й заверши відповіді.')
        return
    if not ADMIN_CHAT_ID.isdigit():
        log.error('ADMIN_CHAT_ID is not configured correctly')
        await ctx.bot.send_message(state['chat_id'], 'Технічна помилка відправлення. Спробуй пізніше.')
        return
    state['phase'] = 'submitting'
    try:
        await send_admin_questionnaire(ctx)
    except TelegramError as exc:
        log.error('Failed to deliver questionnaire: %s', exc)
        state['phase'] = 'review'
        await ctx.bot.send_message(state['chat_id'],
                                   'Не вдалося надіслати анкету. Спробуй ще раз.')
        return
    state['submitted'] = True
    state['phase'] = 'submitted'
    for key in list(state.get('completed', set())):
        await render_completed(ctx, key)
    await reliable_video(ctx.bot, state['chat_id'], VIDEO_NOTE_2,
                         'Дякую. Я отримала твої відповіді та особисто їх перегляну.')
    gift_msg = await ctx.bot.send_message(state['chat_id'],
        '🎁 <b>Подарунок для тебе!</b>\n\n'
        'Поки я переглядаю відповіді, хочу поділитися матеріалом '
        'про прості ранкові звички для кращого самопочуття.',
        parse_mode='HTML',
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton('Отримати подарунок 🎁', callback_data='gift')
        ]]),
    )
    state['gift_prompt_id'] = gift_msg.message_id


async def send_gift(ctx):
    state = user_state(ctx)
    try:
        with open(PDF_PATH, 'rb') as file:
            await ctx.bot.send_document(
                state['chat_id'], document=file, filename='Подарунок.pdf',
                caption='🎁 Ось твій подарунок. Сподіваюся, він буде корисним!')
        state['gift_sent'] = True
        await ctx.bot.send_message(state['chat_id'],
                                   'Дякую за довіру. Я перегляну твою анкету та відповім особисто.')
    except (OSError, TelegramError) as exc:
        log.error('Gift delivery failure: %s', exc)
        await ctx.bot.send_message(state['chat_id'],
                                   'Зараз не вдалося надіслати PDF. Спробуй натиснути ще раз.')


async def cancel(update: Update, ctx):
    user_state(ctx).clear()
    await update.message.reply_text('Анкету зупинено. Напиши /start, щоб почати знову.')


async def media_id(update: Update, ctx):
    msg = update.message
    if str(update.effective_chat.id) != str(ADMIN_CHAT_ID):
        return
    if msg.video_note:
        await msg.reply_text(f'VIDEO_NOTE file_id:\n<code>{escape(msg.video_note.file_id)}</code>',
                             parse_mode='HTML')
    elif msg.voice:
        await msg.reply_text(f'VOICE file_id:\n<code>{escape(msg.voice.file_id)}</code>',
                             parse_mode='HTML')


async def admin_reply(update: Update, ctx):
    msg = update.message
    if str(update.effective_chat.id) != str(ADMIN_CHAT_ID) or not msg.reply_to_message:
        return
    source = msg.reply_to_message.text or msg.reply_to_message.caption or ''
    m = re.search(r'ID:\s*(\d+)', source)
    if not m:
        await msg.reply_text('Відповідай Reply саме на повідомлення «НОВА АНКЕТА».')
        raise ApplicationHandlerStop
    destination = int(m.group(1))
    try:
        if msg.text:
            await ctx.bot.send_message(destination, msg.text)
        elif msg.photo:
            await ctx.bot.send_photo(destination, msg.photo[-1].file_id, caption=msg.caption)
        elif msg.document:
            await ctx.bot.send_document(destination, msg.document.file_id, caption=msg.caption)
        elif msg.voice:
            await ctx.bot.send_voice(destination, msg.voice.file_id)
        elif msg.video_note:
            await ctx.bot.send_video_note(destination, msg.video_note.file_id)
        elif msg.video:
            await ctx.bot.send_video(destination, msg.video.file_id, caption=msg.caption)
        else:
            await msg.reply_text('Такий тип повідомлення поки не підтримується.')
            raise ApplicationHandlerStop
        await msg.reply_text('✅ Доставлено клієнту.')
    except TelegramError as exc:
        log.error('Admin reply delivery failure: %s', exc)
        await msg.reply_text('Не вдалося доставити повідомлення клієнту.')
    raise ApplicationHandlerStop


def main():
    if not BOT_TOKEN:
        raise RuntimeError('BOT_TOKEN is missing')
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(MessageHandler(filters.REPLY, admin_reply), group=-1)
    app.add_handler(CommandHandler('start', start))
    app.add_handler(CommandHandler('cancel', cancel))
    app.add_handler(CallbackQueryHandler(callbacks))
    app.add_handler(MessageHandler(filters.VIDEO_NOTE | filters.VOICE, media_id))
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND | filters.PHOTO | filters.Document.ALL,
        incoming,
    ))
    log.info('Energy bot v2 is running')
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()
