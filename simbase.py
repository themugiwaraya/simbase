import socket
import re
import time
import random 
import os
import pandas as pd
import logging
from selenium import webdriver
from selenium.webdriver.edge.options import Options
from selenium.webdriver.edge.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import StaleElementReferenceException, TimeoutException, NoSuchElementException
import traceback

# ---------------- ЛОГИ ----------------
logging.basicConfig(
    filename="simbase_log.txt",
    level=logging.INFO,
    format="%(asctime)s | %(message)s",
    encoding="utf-8"
)

def write_log(contract_number, request_type, executor_name, status, reg_no="", reg_date=""):
    logging.info(
        f"Рег№: {reg_no} | Дата рег.: {reg_date} | "
        f"Договор: {contract_number} | Тип: {request_type} | "
        f"Исполнитель: {executor_name} | Статус: {status}"
    )

# ---------------- НАСТРОЙКИ ----------------
TASKS_IDLE_WAIT = 300   # 5 минут (300 секунд)
CHECK_INTERVAL = 15
EXECUTOR_FILE = "executors.xlsx"
EDGE_DRIVER_PATH = os.path.join(os.path.dirname(__file__), "msedgedriver.exe")

CLICK_DELAY = 0.8         # задержка после каждого клика
CLICK_JITTER = 0.4        # случайная добавка (0..0.4), чтобы не "робот"
TYPE_DELAY = 0.15         # если где-то появится ввод текста

TEST_MODE = False          # включить тестовый режим
STEP_PAUSE = True         # пауза после каждого шага
DESTRUCTIVE_TEST = True  # True = разрешить SAVE и "Далее" (ОСТОРОЖНО)
TEST_MAX_LIST_PRINT = 30  # сколько заявок печатать в консоль


# ---------------- ПОДКЛЮЧЕНИЕ ----------------
print("=" * 60)
print("   SIMBA BOT - Подключение к Edge")
print("=" * 60)
print()

# Простая проверка порта
def check_debug_port(max_attempts=10):
    for i in range(max_attempts):
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1)
            result = sock.connect_ex(('localhost', 9222))
            sock.close()
            if result == 0:
                return True
            print(f"⏳ Попытка {i+1}/{max_attempts}: ожидание порта 9222...")
            time.sleep(2)
        except:
            time.sleep(2)
    return False

print("🔗 Подключение к Edge...")
if not check_debug_port():
    print("❌ Edge не отвечает на порт 9222")
    print("\nЗапустите BAT файл заново!")
    input("\nНажмите Enter для выхода...")
    exit()

print("✅ Порт 9222 доступен\n")

# Подключение к Edge
try:
    edge_options = Options()
    edge_options.add_experimental_option("debuggerAddress", "localhost:9222")
    
    service = Service(EDGE_DRIVER_PATH)
    driver = webdriver.Edge(service=service, options=edge_options)
    wait = WebDriverWait(driver, 20)
    
    print("✅ Успешно подключено к Edge!")
    print(f"📄 Текущая страница: {driver.title}")
    print(f"🌍 URL: {driver.current_url}\n")
    
except Exception as e:
    print(f"❌ Ошибка подключения: {e}")
    print("\nВозможные причины:")
    print("1. Несовместимость версий Edge и драйвера")
    print("2. Драйвер не найден")
    input("\nНажмите Enter для выхода...")
    exit()

# Проверка что мы на Simbase
if "simbase.allgate.kz" not in driver.current_url.lower():
    print("⚠️  Вы не на странице Simbase!")
    print("Переходим на Simbase...")
    driver.get("https://simbase.allgate.kz")
    time.sleep(5)
    
    if "simbase.allgate.kz" not in driver.current_url.lower():
        print("❌ Не удалось перейти на Simbase")
        print("Войдите вручную и перезапустите бота")
        input("\nНажмите Enter для выхода...")
        exit()

print("✅ Подключено к Simbase\n")
print("=" * 60)
print("   Запуск бота...")
print("=" * 60)
print()

def click_pause(mult=1.0):
    time.sleep((CLICK_DELAY * mult) + random.uniform(0, CLICK_JITTER))

def step_pause(msg="Нажми Enter чтобы продолжить..."):
    if TEST_MODE and STEP_PAUSE:
        input(f"\n🧪 {msg}\n")

def run_step(step_name, fn):
    print(f"\n{'='*70}")
    print(f"🧪 STEP: {step_name}")
    print(f"{'='*70}")
    try:
        result = fn()
        print(f"✅ STEP OK: {step_name}")
        step_pause("Проверь глазами в браузере и жми Enter.")
        return result
    except Exception as e:
        print(f"❌ STEP FAIL: {step_name}")
        print("Причина:", e)
        print("\nTRACEBACK:")
        print(traceback.format_exc())
        logging.error(f"STEP FAIL [{step_name}]: {e}\n{traceback.format_exc()}")
        step_pause("Остановились на ошибке.")
        raise
def safe_click(el, name="element", use_js=True):
    try:
        if use_js:
            driver.execute_script("arguments[0].click();", el)
        else:
            el.click()
        click_pause()
        return True
    except StaleElementReferenceException:
        raise Exception(f"STALE при клике: {name}")

def click_next_card(timeout=10):
    """
    Кликает кнопку 'Вперед' (следующая заявка) в верхней навигации.
    """
    try:
        btn = WebDriverWait(driver, timeout).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, "a.a_nav_right[title='Вперед']"))
        )
        safe_click(btn, "a_nav_right(Вперед)", use_js=True)
        wait_for_page_load()
        time.sleep(1)
        return True
    except TimeoutException:
        print("❌ Кнопка 'Вперед' не найдена/не кликабельна")
        return False
    except StaleElementReferenceException:
        print("⚠️ STALE на кнопке 'Вперед' — пробуем ещё раз")
        try:
            btn = WebDriverWait(driver, timeout).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, "a.a_nav_right[title='Вперед']"))
            )
            safe_click(btn, "a_nav_right retry", use_js=True)
            wait_for_page_load()
            time.sleep(1)
            return True
        except Exception as e:
            print("❌ Повтор не помог:", e)
            return False
        
def get_top_action_titles() -> list[str]:
    """
    Читает title у кнопок сверху (в td.main_tab_buts).
    Возвращает список title'ов (например: ['Редактировать','Отозвать',...])
    """
    try:
        cell = driver.find_element(By.CSS_SELECTOR, "td.main_tab_buts")
        btns = cell.find_elements(By.CSS_SELECTOR, "a[title]")
        titles = []
        for b in btns:
            t = (b.get_attribute("title") or "").strip()
            if t:
                titles.append(t)
        return titles
    except:
        return []

def has_any_state_change_buttons() -> bool:
    """
    Есть ли кнопки смены статуса (sb-js-occ-state-change-button).
    На активных карточках обычно есть 'Отозвать', 'Отправить на доработку', 'Создание ...' и т.д.
    """
    try:
        cell = driver.find_element(By.CSS_SELECTOR, "td.main_tab_buts")
        btns = cell.find_elements(By.CSS_SELECTOR, "a.sb-js-occ-state-change-button[title]")
        return len(btns) > 0
    except:
        return False

def has_next_nav_button(timeout=2) -> bool:
    """Есть ли кнопка 'Вперед' (следующая карточка)"""
    try:
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "a.a_nav_right[title='Вперед']"))
        )
        return True
    except:
        return False

def is_finished_or_not_actionable_card() -> bool:
    """
    Правило:
    - Если мы в режиме редактирования -> карточка точно живая (НЕ finished),
      просто надо уметь нажать Отменить/Сохранить.
    - Если есть кнопка 'Вперед' -> можно листать дальше (тоже НЕ finished).
    - Finished/нерабочая = когда нет 'Вперед' И при этом нет ни state-кнопок, ни edit-кнопки.
    """
    # если в edit — НЕ finished
    if is_in_edit_mode():
        print("🧩 Сейчас режим редактирования (есть 'Отменить') → карточка не finished")
        return False

    titles = get_top_action_titles()
    state_buttons = has_any_state_change_buttons()
    next_btn = has_next_nav_button(timeout=2)

    # debug
    print("🧩 Top buttons:", titles)
    print("🧩 has_state_buttons:", state_buttons, "has_next:", next_btn)

    # если есть 'Вперед' — точно можно работать дальше
    if next_btn:
        return False

    # если есть 'Редактировать' — карточка живая, просто не в edit
    if any(t.lower() == "редактировать" for t in titles):
        return False

    # иначе похоже на завершенную/нерабочую
    if not state_buttons and not next_btn:
        return True

    return False

def has_revoke_button() -> bool:
    titles = [t.lower() for t in get_top_action_titles()]
    return any("отозвать" == t or "отозвать" in t for t in titles)
        
def is_in_edit_mode():
    try:
        el = driver.find_element(By.CSS_SELECTOR, "a.cancel.button")
        return el.is_displayed()
    except:
        return False

def cancel_if_edit_mode():
    if not is_in_edit_mode():
        return False
    try:
        btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "a.cancel.button")))
        safe_click(btn, "cancel.button", use_js=True)
        # ждём, что режим редактирования реально выключился
        WebDriverWait(driver, 10).until(lambda d: not is_in_edit_mode())
        wait_for_page_load()
        time.sleep(0.5)
        return True
    except Exception as e:
        print("⚠️ Не удалось выйти из режима редактирования (Cancel):", e)
        return False

# Ждём полной загрузки страницы
def wait_for_page_load(timeout=20):
    try:
        WebDriverWait(driver, timeout).until(
            lambda d: d.execute_script("return document.readyState") == "complete"
        )
        time.sleep(0.5)
    except:
        pass

wait_for_page_load()

# ---------------- ЗАГРУЗКА EXCEL ----------------
try:
    executor_rules = pd.read_excel(EXECUTOR_FILE, header=1)
    executor_rules.fillna("", inplace=True)
    # FIX: чистим заголовки
    executor_rules.columns = (
        executor_rules.columns.astype(str)
        .str.replace("\ufeff", "", regex=False)   # BOM
        .str.replace("\xa0", " ", regex=False)    # NBSP
        .str.replace("\n", " ", regex=False)      # переносы
        .str.strip()
    )

    print("📌 Колонки Excel:", [repr(c) for c in executor_rules.columns])
    print(f"✅ Загружен файл исполнителей: {EXECUTOR_FILE}")
    print(f"📊 Строк в файле: {len(executor_rules)}\n")
except FileNotFoundError:
    print(f"❌ Файл {EXECUTOR_FILE} не найден!")
    input("\nНажмите Enter для выхода...")
    exit()
except Exception as e:
    print(f"❌ Ошибка при чтении {EXECUTOR_FILE}: {e}")
    input("\nНажмите Enter для выхода...")
    exit()

# ---------------- РАБОТА С ВКЛАДКАМИ ----------------
def is_tab_open(tab_title):
    """Проверяет, открыта ли вкладка"""
    try:
        tabs = driver.find_elements(By.CSS_SELECTOR, ".box_ear_toggle")
        for tab in tabs:
            title_el = tab.find_element(By.CLASS_NAME, "box_title_text")
            title = title_el.text.strip().lower()
            classes = tab.get_attribute("class") or ""
            
            if tab_title.lower() in title:
                return "active" in classes
        return False
    except:
        return False

def open_tab_if_needed(tab_title):
    """Открывает вкладку только если она не активна"""
    try:
        tabs = driver.find_elements(By.CSS_SELECTOR, ".box_ear_toggle")
        
        for tab in tabs:
            title_el = tab.find_element(By.CLASS_NAME, "box_title_text")
            title = title_el.text.strip().lower()
            classes = tab.get_attribute("class") or ""
            
            if tab_title.lower() in title:
                if "active" in classes:
                    print(f"✅ Вкладка '{tab_title}' уже открыта")
                    return True
                
                print(f"➡️ Открываем вкладку '{tab_title}'")
                driver.execute_script("arguments[0].click();", tab)
                
                # Ждём активации вкладки
                WebDriverWait(driver, 10).until(
                    lambda d: "active" in tab.get_attribute("class")
                )
                time.sleep(0.5)
                return True
        
        print(f"❌ Вкладка '{tab_title}' не найдена")
        return False
    except Exception as e:
        print(f"❌ Ошибка при открытии вкладки '{tab_title}': {e}")
        return False

# ---------------- РЕГИОНЫ ----------------
ALMATY_COLUMNS = ["г. Алматы", "г. Талдыкорган", "Алматинская область", "область Жетісу"]
ASTANA_COLUMNS = ["г. Астана", "г. Косшы"]

def detect_region_columns(address, region, oblast, contract_number):
    addr = (address or "").lower()
    if any(x in addr for x in ["алматы", "талдыкорган", "алматинск", "жетісу", "жетысу"]):
        return ALMATY_COLUMNS
    if any(x in addr for x in ["астана", "косшы"]):
        return ASTANA_COLUMNS

    region_lower = (region or "").lower()
    oblast_lower = (oblast or "").lower()
    if any(x in region_lower for x in ["алматы", "талдыкорган", "алматинск", "жетісу", "жетысу"]) or \
       any(x in oblast_lower for x in ["алматы", "талдыкорган", "алматинск", "жетісу", "жетысу"]):
        return ALMATY_COLUMNS
    if any(x in region_lower for x in ["астана", "косшы"]) or \
       any(x in oblast_lower for x in ["астана", "косшы"]):
        return ASTANA_COLUMNS

    if contract_number and "/" in contract_number:
        code = contract_number.split("/")[1][:2]
        if code in ["02", "05", "19"]:
            return ALMATY_COLUMNS
        if code in ["01"]:
            return ASTANA_COLUMNS

    if not any([address, region, oblast, contract_number]):
        return None
    return ["Остальные регионы"]

def normalize_text(s: str) -> str:
    if not s:
        return ""
    s = str(s).lower()
    s = s.replace("\xa0", " ")
    s = s.replace("ё", "е")
    s = re.sub(r"\s+", " ", s)
    return s.strip()

def find_executor(region_columns, appeal_type):
    target = normalize_text(appeal_type)

    for _, row in executor_rules.iterrows():
        excel_appeal = normalize_text(row.get("Тип обращения", ""))

        # ✅ строгое совпадение по нормализованному тексту
        if excel_appeal != target:
            continue

        # ✅ выбор исполнителя по колонке региона
        for col in region_columns:
            executor = str(row.get(col, "")).strip()
            if executor and executor.lower() != "не отписывать":
                return executor

    return None 

def find_executor_smart(region_columns, appeal_type, short_content):
    """
    Приоритет:
    1) если есть short_content -> ищем в Excel как "Тип обращения" по short_content
    2) иначе/если не найдено -> ищем по appeal_type
    Возвращает (executor_name, matched_key)
    """
    sc = (short_content or "").strip()

    if sc:
        ex = find_executor(region_columns, sc)
        if ex:
            return ex, f"Краткое содержание: {sc}"

    ex2 = find_executor(region_columns, appeal_type)
    if ex2:
        return ex2, f"Тип обращения: {appeal_type}"

    return None, ""

def select_by_contains(select_el, short_name: str) -> bool:
    """
    Выбирает option, если short_name содержится в тексте option (после normalize).
    Возвращает True/False (не строку), чтобы не ломаться на пустом option.text.
    """
    short = normalize_text(short_name)
    sel = Select(select_el)

    for opt in sel.options:
        txt = normalize_text(opt.text)
        if short and short in txt:
            sel.select_by_visible_text(opt.text)   # выбор
            return True

    return False

def ensure_executor_select_any(executor_name: str, timeout=12):
    """
    Ищет select, в котором есть executor_name (contains).
    Работает для разных name: of_2782..., of_69803... и т.п.
    """
    ex_norm = normalize_text(executor_name)

    def pick_best_select():
        selects = driver.find_elements(By.CSS_SELECTOR, "select.field_select, select")
        for sel_el in selects:
            try:
                sel = Select(sel_el)
                for opt in sel.options:
                    if ex_norm and ex_norm in normalize_text(opt.text):
                        return sel_el
            except:
                continue
        return None

    # 1) пробуем сразу
    found = pick_best_select()
    if found:
        return found

    # 2) если не нашли — пробуем нажать "Передать на исполнение" (часто раскрывает форму)
    try:
        cell = driver.find_element(By.CSS_SELECTOR, "td.main_tab_buts")
        btns = cell.find_elements(By.CSS_SELECTOR, "a.sb-js-occ-state-change-button[title]")
        for b in btns:
            t = (b.get_attribute("title") or "").strip().lower()
            if "передать на исполнение" in t:
                print("➡️ Нажимаем 'Передать на исполнение' чтобы появилась форма")
                safe_click(b, "state:Передать на исполнение", use_js=True)
                wait_for_page_load()
                time.sleep(0.8)
                break
    except:
        pass

    # 3) ждём пока появится подходящий select
    end = time.time() + timeout
    while time.time() < end:
        found = pick_best_select()
        if found:
            return found
        time.sleep(0.3)

    raise TimeoutException(f"Не найден select с исполнителем (contains): {executor_name}")

def select_by_contains_js(select_el, short_name: str) -> bool:
    short = normalize_text(short_name)
    sel = Select(select_el)

    for opt in sel.options:
        txt = normalize_text(opt.text)
        if short and short in txt:
            value = opt.get_attribute("value")
            driver.execute_script("""
                const sel = arguments[0];
                const val = arguments[1];
                for (let i=0; i<sel.options.length; i++){
                    if (sel.options[i].value === val){
                        sel.selectedIndex = i;
                        break;
                    }
                }
                sel.value = val;
                sel.dispatchEvent(new Event('change', {bubbles:true}));
                sel.dispatchEvent(new Event('input', {bubbles:true}));
            """, select_el, value)
            time.sleep(0.2)
            return True
    return False

def with_stale_retry(fn, tries=3, name="step"):
    last = None
    for i in range(tries):
        try:
            return fn()
        except StaleElementReferenceException as e:
            last = e
            print(f"⚠️ STALE в {name} (попытка {i+1}/{tries}) — перехватываем и пробуем заново")
            time.sleep(0.6)
    raise last

# ---------------- НАВИГАЦИЯ ----------------
def open_tasks_page():
    """Открываем раздел 'Мои задачи'"""
    print("🔄 Переходим в раздел задач...")
    try:
        tasks_button = wait.until(
            EC.element_to_be_clickable((By.XPATH, "//a[@title='Мои задачи']"))
        )
        tasks_button.click()
        wait_for_page_load()
        print("✅ Раздел задач открыт\n")
        time.sleep(1)
    except Exception as e:
        logging.error(f"Не удалось открыть раздел задач: {e}")
        print("❌ Не удалось открыть раздел задач:", e)
        time.sleep(CHECK_INTERVAL)
        driver.refresh()
        wait_for_page_load()

def open_in_progress_block():
    """Возвращает список ссылок на заявки в блоке 'На исполнении'"""
    try:
        block = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located(
                (By.XPATH, "//div[contains(.,'На исполнении')]")
            )
        )
        parent_table = block.find_element(By.XPATH, ".//ancestor::table")
        links = parent_table.find_elements(By.CSS_SELECTOR, "td.js_list_dflt_col_3 a")
        return links
    except Exception as e:
        logging.error(f"Не удалось найти блок 'На исполнении': {e}")
        return []
    
def open_first_target_from_tasks():
    """
    Открывает первую заявку из блока 'На исполнении', которая в названии
    содержит 'Авторезолюция' или 'Входящее обращение'.
    Возвращает True если открыли, иначе False.
    """
    open_tasks_page()

    links = open_in_progress_block()
    print(f"📋 В 'На исполнении' ссылок: {len(links)}")

    for l in links:
        t = (l.text or "").strip()
        if "Авторезолюция" in t or "Входящее обращение" in t or "ФЛ-" in t:
            print("✅ Открываем первую целевую:", t)
            safe_click(l, "first_target_link", use_js=True)
            wait_for_page_load()
            time.sleep(1)
            return True

    print("⚠️ Целевых заявок в таблице не найдено")
    return False

def return_to_tasks_and_wait_for_targets():
    print("🏠 Возврат в 'Мои задачи' и ожидание новых целевых заявок...")
    while True:
        open_tasks_page()
        links = open_in_progress_block()

        for l in links:
            t = (l.text or "").strip()
            if "Авторезолюция" in t or "Входящее обращение" in t or "ФЛ-" in t:
                print("✅ Появилась целевая заявка:", t)
                return True

        print(f"📭 Целевых пока нет. Спим {TASKS_IDLE_WAIT} сек (≈{TASKS_IDLE_WAIT//60} мин)...")
        time.sleep(TASKS_IDLE_WAIT)
        driver.refresh()
        wait_for_page_load()

def go_to_tasks_wait_and_open_first_target():
    if return_to_tasks_and_wait_for_targets():
        return open_first_target_from_tasks()
    return False

def after_any_transition_check():
    # ✅ если вдруг попали в edit — выходим и НЕ считаем это finished
    cancel_if_edit_mode()

    if is_finished_or_not_actionable_card():
        print("✅ Попали на завершённую/нерабочую карточку → уходим в 'Мои задачи' и ждём новые")
        go_to_tasks_wait_and_open_first_target()
        return True
    return False



# ---------------- СБОР ДАННЫХ ----------------
def get_contract_number():
    blocks = driver.find_elements(By.CSS_SELECTOR, "div.field_view_value_container")
    for b in blocks:
        match = re.search(r"[А-ЯA-Z]+/\d+", b.text)
        if match:
            return match.group(0)
    return ""

def get_appeal_type():
    """Берём значение именно поля 'Тип обращения' (а не первый obj_field_param)."""
    xpaths = [
        # 1) Самый надёжный: по data-field-label
        "//table[contains(@class,'udf_table') and @data-field-label='Тип обращения']"
        "//div[contains(@class,'field_view_value_container')]//span[contains(@class,'obj_field_param')]",

        # 2) По тексту лейбла 'Тип обращения'
        "//table[contains(@class,'udf_table')]"
        "[.//span[contains(@class,'js_label_text') and normalize-space()='Тип обращения']]"
        "//div[contains(@class,'field_view_value_container')]//span[contains(@class,'obj_field_param')]",

        # 3) Запасной: искать 'Тип обращения' рядом с td-лейблом
        "//span[normalize-space()='Тип обращения']/ancestor::tr[1]"
        "//span[contains(@class,'obj_field_param')]",
    ]

    for xp in xpaths:
        try:
            el = driver.find_element(By.XPATH, xp)
            txt = (el.text or "").strip()
            if txt:
                return txt
        except:
            continue

    return ""

def get_udf_value_by_label(label: str) -> str:
    """
    Читает значение UDF-поля по data-field-label или по тексту лейбла.
    Пример: label="Рег. №" или label="Дата регистрации"
    """
    # 1) самый надежный — data-field-label
    try:
        el = driver.find_element(
            By.XPATH,
            f"//table[contains(@class,'udf_table') and @data-field-label='{label}']"
            "//div[contains(@class,'js_field_view_value_container')]"
        )
        return (el.text or "").strip()
    except:
        pass

    # 2) запасной — по видимому тексту label в span.js_label_text
    try:
        el = driver.find_element(
            By.XPATH,
            f"//span[contains(@class,'js_label_text') and normalize-space()='{label}']"
            "/ancestor::table[contains(@class,'udf_table')][1]"
            "//div[contains(@class,'js_field_view_value_container')]"
        )
        return (el.text or "").strip()
    except:
        return ""


def get_reg_number() -> str:
    return get_udf_value_by_label("Рег. №")


def get_registration_date() -> str:
    return get_udf_value_by_label("Дата регистрации")


def get_short_content():
    """
    Читает поле 'Краткое содержание'.
    В Simbase значение часто лежит в следующем tr.tpl_value_bottom
    после строки с label.
    """
    try:
        # находим span с текстом "Краткое содержание"
        label_span = driver.find_element(
            By.XPATH,
            "//span[contains(@class,'js_label_text') and normalize-space()='Краткое содержание']"
        )

        # поднимаемся до TR где лежит label
        label_tr = label_span.find_element(By.XPATH, "./ancestor::tr[1]")

        # берём следующий TR с классом tpl_value_bottom и там value_container
        value_el = label_tr.find_element(
            By.XPATH,
            "following-sibling::tr[contains(@class,'tpl_value_bottom')][1]"
            "//div[contains(@class,'field_view_value_container')]"
        )

        return (value_el.text or "").strip()
    except:
        return ""


def get_address():
    blocks = driver.find_elements(By.CSS_SELECTOR, "div.field_view_value_container")
    for b in blocks:
        if "обл" in b.text.lower() or "г." in b.text.lower():
            return b.text
    return ""

def get_region():
    try:
        return driver.find_element(By.XPATH, "//span[text()='Регион']/../../following-sibling::td//span").text
    except:
        return ""

def get_oblast():
    try:
        return driver.find_element(By.XPATH, "//span[text()='Область']/../../following-sibling::td//span").text
    except:
        return ""

def extract_address_from_pdf():

    try:
        preview_btn = driver.find_element(By.CSS_SELECTOR, ".js_pdf_preview")
        driver.execute_script("arguments[0].click();", preview_btn)

        time.sleep(2)

        # переключаемся в iframe PDF если есть
        iframes = driver.find_elements(By.CSS_SELECTOR, "iframe")
        for iframe in iframes:
            try:
                driver.switch_to.frame(iframe)
                spans = driver.find_elements(By.CSS_SELECTOR, ".textLayer span")

                if spans:
                    break

                driver.switch_to.default_content()

            except:
                driver.switch_to.default_content()

        spans = driver.find_elements(By.CSS_SELECTOR, ".textLayer span")

        for i, span in enumerate(spans):

            txt = span.text.strip().lower()

            if txt.startswith("адрес"):

                for j in range(i+1, min(i+10, len(spans))):

                    addr = spans[j].text.strip()

                    if addr:
                        print("📍 Адрес найден:", addr)
                        driver.switch_to.default_content()
                        return addr

        driver.switch_to.default_content()

    except Exception as e:
        print("PDF error:", e)
        driver.switch_to.default_content()

    return ""

def skip_card(reason=""):
    smart_next(f"Пропуск:{reason}")
    after_any_transition_check()

def get_card_header_text(timeout=5) -> str:
    """
    Читает зеленый заголовок карточки по центру:
    <div class="js_field_view_value_container field_view_value_container">...</div>
    """
    try:
        el = WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, "div.field_view_no_label .js_field_view_value_container")
            )
        )
        return (el.text or "").strip()
    except:
        return ""

def is_target_card_header(text: str) -> bool:
    t = normalize_text(text)

    if ("авторезолюция" in t) or ("входящее обращение" in t):
        return True
    
    return "фл-" in t


def ensure_target_card_or_skip(max_skips=30):
    for i in range(max_skips):
        header = get_card_header_text()
        print(f"🧾 Заголовок карточки: {header}")

        if is_target_card_header(header):
            print("✅ Это целевая карточка")
            return True

        # ✅ Новое правило: если нецелевая и есть "Отозвать" — выходим в "Мои задачи"
        if has_revoke_button():
            print("🛑 Нецелевая карточка + есть 'Отозвать' → уходим в 'Мои задачи' и мониторим новые")
            go_to_tasks_wait_and_open_first_target()
            return True

        print("➡️ Не целевая карточка — пропускаем")
        smart_next("Не целевая карточка — пропускаем")

        if after_any_transition_check():
            continue

    raise Exception(f"Слишком много пропусков подряд (>{max_skips}). Возможно, нет целевых карточек.")



def smart_next(reason=""):
    """
    Универсальный 'идём дальше':
    - если в режиме редактирования -> Отменить
    - если кнопки 'Вперед' есть -> жмём её
    - если 'Вперед' нет -> уходим в 'Мои задачи' и открываем первую целевую
    """
    if reason:
        print(f"➡️ {reason}")

    # 1) выходим из edit если надо
    cancel_if_edit_mode()

    # 2) пробуем 'Вперед'
    if has_next_nav_button(timeout=1):
        if click_next_card():
            return True

    # 3) если 'Вперед' нет (часто в "Мои задачи" или в завершенной карточке)
    print("ℹ️ Нет кнопки 'Вперед' → возвращаемся в 'Мои задачи'")
    go_to_tasks_wait_and_open_first_target()
    return True
# ---------------- ОБРАБОТКА ЗАЯВКИ ----------------
def process_current_card():
    """
    Обрабатывает ТЕКУЩУЮ открытую карточку (без клика по ссылке).
    В конце переходит на следующую карточку через кнопку 'Вперед'.
    """
    wait_for_page_load()
    time.sleep(0.5)

    # Войти в edit (если кнопка есть)
    try:
        edit_btn = driver.find_element(By.CSS_SELECTOR, "a.edit.button")
        if edit_btn.is_displayed():
            safe_click(edit_btn, "edit.button", use_js=True)
            wait_for_page_load()
            time.sleep(1)
    except:
        pass

    # Вкладка СВЕДЕНИЯ
    if not open_tab_if_needed("СВЕДЕНИЯ"):
        skip_card("не удалось открыть вкладку СВЕДЕНИЯ")
        return

    # Данные
    contract = get_contract_number()
    appeal_type = get_appeal_type()
    address = get_address()
    region = get_region()
    oblast = get_oblast()
    short_content = get_short_content()
    reg_no = get_reg_number()
    reg_date = get_registration_date()
    print("reg_no:", reg_no)
    print("reg_date:", reg_date)
    print("short_content:", short_content)
    print("contract:", contract)
    print("appeal_type:", appeal_type)

    # Адрес из PDF (если пусто)
    if not address:
        address = extract_address_from_pdf()

    # Региональные колонки
    region_columns = detect_region_columns(address, region, oblast, contract)
    if region_columns is None:
        write_log(contract, appeal_type, "Нет данных", "Пропуск", reg_no, reg_date)
        skip_card("не удалось определить регион / нет данных")
        return

    # Исполнитель
    executor_name, matched_by = find_executor_smart(
    region_columns,
    appeal_type,
    short_content
    )

    if not executor_name:
        write_log(contract, appeal_type, "Не найден", "Пропуск", reg_no, reg_date)
        skip_card("в Excel нет исполнителя (ни по краткому, ни по типу)")
        return

    print(f"👤 Назначаем: {executor_name} (подбор по: {matched_by})")

    write_log(contract, appeal_type, executor_name, "Начато", reg_no, reg_date)

    # Вкладка ХОД ИСПОЛНЕНИЯ
    if not open_tab_if_needed("ХОД ИСПОЛНЕНИЯ"):
        write_log(contract, appeal_type, executor_name, "Ошибка (вкладка)", reg_no, reg_date)
        skip_card("не удалось открыть вкладку ХОД ИСПОЛНЕНИЯ")
        return

    try:
        def assign_executor_flow():
            # 1) находим select с нужным исполнителем
            select_el = ensure_executor_select_any(executor_name, timeout=12)

            # 2) выбираем исполнителя (JS)
            ok = select_by_contains_js(select_el, executor_name)
            if not ok:
                sel = Select(select_el)
                sample = [o.text for o in sel.options[:30]]
                raise Exception(f"Исполнителя '{executor_name}' нет в select\nПримеры option: {sample}")

            # 3) даём UI перерисоваться и берём select заново (анти-stale)
            time.sleep(0.4)
            select_el2 = ensure_executor_select_any(executor_name, timeout=6)
            sel2 = Select(select_el2)
            current = (sel2.first_selected_option.text or "").strip()
            print("✅ Выбрано сейчас:", repr(current))

            # 4) SAVE + Далее
            if DESTRUCTIVE_TEST:
                save_btn = wait.until(EC.element_to_be_clickable((By.NAME, "save")))
                safe_click(save_btn, "save", use_js=True)
                wait_for_page_load()
                time.sleep(1)

                next_btn = wait.until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, "a.sb-js-occ-state-change-button"))
                )
                safe_click(next_btn, "next(Далее)", use_js=True)
                wait_for_page_load()
                time.sleep(1)

                if after_any_transition_check():
                    return
            else:
                print("🧪 DESTRUCTIVE_TEST=False → не жмём Save/Далее")

        # ✅ запускаем с ретраем на STALE
        with_stale_retry(assign_executor_flow, tries=3, name="assign_executor_flow")


        # Переход к следующей карточке
        ok = click_next_card()
        if not ok:
            raise Exception("Не удалось нажать 'Вперед' после обработки")
        if after_any_transition_check():
            return
        write_log(contract, appeal_type, executor_name, "Создана Резолюция", reg_no, reg_date)
        print("✅ Карточка обработана\n")

    except Exception as e:
        print(f"❌ Ошибка при назначении: {e}")
        logging.error(f"Ошибка назначения для {contract}: {e}\n{traceback.format_exc()}")
        write_log(contract, appeal_type, executor_name, "Ошибка",reg_no, reg_date)
        skip_card("ошибка при назначении")

def process_one_request(link):
    wait_for_page_load()
    safe_click(link, "task_link", use_js=True)
    wait_for_page_load()
    time.sleep(1)

    #проверяем что мы на нужной карточке, если нет — пропускаем
    ensure_target_card_or_skip(max_skips=30)

    # Пытаемся открыть режим редактирования
    try:
        edit_btn = driver.find_element(By.CSS_SELECTOR, "a.edit.button")
        if edit_btn.is_displayed():
            edit_btn.click()
            wait_for_page_load()
            time.sleep(1)
    except:
        pass

    # ✅ УМНОЕ ОТКРЫТИЕ ВКЛАДКИ "СВЕДЕНИЯ"
    if not open_tab_if_needed("СВЕДЕНИЯ"):
        print("⚠️ Не удалось открыть вкладку СВЕДЕНИЯ")
        skip_card("не удалось открыть вкладку СВЕДЕНИЯ")
        return

    # Собираем данные
    contract = get_contract_number()
    appeal_type = get_appeal_type()
    address = get_address()
    region = get_region()
    oblast = get_oblast()
    reg_no = get_reg_number()
    reg_date = get_registration_date()
    print("reg_no:", reg_no)
    print("reg_date:", reg_date)


    # Если адреса нет - пробуем извлечь из PDF
    if not address:
        address = extract_address_from_pdf()

    # Определяем регион (ПОСЛЕ того как address обновился)
    region_columns = detect_region_columns(address, region, oblast, contract)
    if region_columns is None:
        write_log(contract, appeal_type, "Нет данных", "Пропуск",reg_no, reg_date)
        skip_card("не удалось определить регион / нет данных")
        return
    
    # Ищем исполнителя
    executor_name = find_executor(region_columns, appeal_type)
    if not executor_name:
        write_log(contract, appeal_type, "Не найден", "Пропуск",reg_no, reg_date)
        skip_card("в Excel нет исполнителя для типа/региона")
        return

    print(f"👤 Назначаем: {executor_name}")
    write_log(contract, appeal_type, executor_name, "Начато",reg_no, reg_date)

    # ✅ УМНОЕ ОТКРЫТИЕ ВКЛАДКИ "ХОД ИСПОЛНЕНИЯ"
    if not open_tab_if_needed("ХОД ИСПОЛНЕНИЯ"):
        print("⚠️ Не удалось открыть вкладку ХОД ИСПОЛНЕНИЯ")
        write_log(contract, appeal_type, executor_name, "Ошибка (вкладка)",reg_no, reg_date)
        skip_card("не удалось открыть вкладку ХОД ИСПОЛНЕНИЯ")
        return

    try:
        # Ищем select заново (элементы могли обновиться)
        select_element = wait.until(
            EC.presence_of_element_located((By.TAG_NAME, "select"))
        )
        select = Select(select_element)
        select.select_by_visible_text(executor_name)
        time.sleep(0.5)

        # Сохраняем
        wait.until(
            EC.element_to_be_clickable((By.NAME, "save"))
        ).click()
        wait_for_page_load()
        time.sleep(1)

        # Кнопка "Далее"
        next_btn = driver.find_element(By.CSS_SELECTOR, "a.sb-js-occ-state-change-button")
        next_btn.click()
        wait_for_page_load()
        time.sleep(1)

        # Переход к следующей заявке
        try:
            driver.find_element(By.CSS_SELECTOR, "a.a_nav_right").click()
            wait_for_page_load()
            time.sleep(1)
        except:
            pass

        write_log(contract, appeal_type, executor_name, "Исполнено",reg_no, reg_date)
        print("✅ Заявка обработана\n")

    except Exception as e:
        print(f"❌ Ошибка при назначении: {e}")
        logging.error(f"Ошибка назначения для {contract}: {e}")
        write_log(contract, appeal_type, executor_name, "Ошибка",reg_no, reg_date)
        skip_card("ошибка при назначении")

def cancel_and_next():
    try:
        driver.find_element(By.CSS_SELECTOR, "a.cancel.button").click()
        wait_for_page_load()
        time.sleep(1)
    except:
        pass

    try:
        driver.find_element(By.CSS_SELECTOR, "a.a_nav_right").click()
        wait_for_page_load()
        time.sleep(1)
    except:
        pass

# ---------------- ГЛАВНЫЙ ЦИКЛ ----------------
def main_loop():
    print("🤖 Запуск главного цикла обработки заявок...\n")
    open_tasks_page()
    
    while True:
        try:
            links = open_in_progress_block()
            if not links:
                print("📭 Нет заявок на странице, ждём...")
                time.sleep(CHECK_INTERVAL)
                driver.refresh()
                wait_for_page_load()
                continue

            print(f"📋 Найдено заявок: {len(links)}")
            
            for link in links:
                link_text = link.text
                print(f"\n🔍 Проверка: {link_text}")
                
                if "Авторезолюция" in link_text or "Входящее обращение" in link_text:
                    print(f"✅ Обрабатываем: {link_text}")
                    process_one_request(link)
                else:
                    print(f"➡ Пропуск: {link_text}")

            try:
                driver.find_element(By.CSS_SELECTOR, "a.a_nav_right").click()
                wait_for_page_load()
                time.sleep(1)
            except:
                print("\n✅ Все заявки обработаны")
                print(f"⏳ Ожидание {CHECK_INTERVAL} сек...\n")
                time.sleep(CHECK_INTERVAL)
                driver.refresh()
                wait_for_page_load()

        except KeyboardInterrupt:
            print("\n\n🛑 Бот остановлен")
            break
        except Exception as e:
            logging.error(f"Ошибка: {e}")
            print(f"❌ Ошибка: {e}")
            print("🔄 Перезагрузка...\n")
            driver.refresh()
            wait_for_page_load()
            time.sleep(5)

def main_loop_hybrid():
    """
    ГИБРИДНЫЙ РЕЖИМ:
    1) Один раз открываем первую целевую заявку по ссылке из "Мои задачи"
    2) Дальше крутимся по карточкам только кнопкой "Вперед"
       - ensure_target_card_or_skip() пропускает нецелевые карточки
       - process_current_card() обрабатывает целевую и жмёт "Вперед"
    """
    print("🤖 Hybrid режим: 1 раз открываем по ссылке, дальше только 'Вперед'\n")

    if not open_first_target_from_tasks():
        print("📭 Нет целевых заявок — ждём/выходим")
        time.sleep(CHECK_INTERVAL)
        return

    while True:
        try:
            # Пропуск нецелевых карточек (по ЗЕЛЕНОМУ заголовку сверху)
            ensure_target_card_or_skip(max_skips=50)

            # Обработка текущей карточки (и переход на следующую через 'Вперед')
            process_current_card()

        except KeyboardInterrupt:
            print("\n\n🛑 Остановлено пользователем")
            break
        except Exception as e:
            print("❌ Ошибка hybrid:", e)
            logging.error(f"Ошибка hybrid: {e}\n{traceback.format_exc()}")
            driver.refresh()
            wait_for_page_load()
            time.sleep(3)
            continue

def test_pipeline_full():
    # STEP 1 — мы на simbase
    def s1():
        wait_for_page_load()
        print("URL:", driver.current_url)
        print("Title:", driver.title)
        if "simbase.allgate.kz" not in driver.current_url.lower():
            raise Exception("Не на simbase.allgate.kz")
    run_step("Проверка страницы Simbase", s1)

    # STEP 2 — открыть "Мои задачи"
    def s2():
        open_tasks_page()
        print("URL после 'Мои задачи':", driver.current_url)
    run_step("Открытие раздела 'Мои задачи'", s2)

    # STEP 3 — вывести список (один раз)
    def s3():
        links = open_in_progress_block()
        print("Ссылок в 'На исполнении':", len(links))
        for i, l in enumerate(links[:TEST_MAX_LIST_PRINT], start=1):
            print(f"{i}) {(l.text or '').strip()}")
        return links
    links = run_step("Поиск блока 'На исполнении' и вывод списка", s3)

    if not links:
        print("📭 Нет заявок в 'На исполнении' — ждём/выход...")
        return

    # STEP 4+5 — открыть ПЕРВУЮ целевую по ссылке (один раз)
    def s45_open_first_target():
        links2 = open_in_progress_block()
        target = None
        target_text = None

        for l in links2:
            t = (l.text or "").strip()
            if "Авторезолюция" in t or "Входящее обращение" in t:
                target = l
                target_text = t
                break

        if not target:
            raise Exception("Целевых заявок нет (Авторезолюция/Входящее обращение)")

        print("✅ Открываем первую целевую:", target_text)
        safe_click(target, "first_target_link", use_js=True)
        wait_for_page_load()
        time.sleep(1)
        print("URL заявки:", driver.current_url)
        return True

    run_step("Открытие первой целевой заявки (по ссылке)", s45_open_first_target)

    # ✅ ДАЛЬШЕ: только по карточкам (НЕ трогаем 'На исполнении')
    while True:
        try:
            # STEP 5.5 — проверка заголовка и автопропуск до целевой карточки
            def s55():
                ensure_target_card_or_skip(max_skips=50)
            run_step("Проверка заголовка и пропуск нецелевых карточек", s55)

            # STEP 6 — попробовать открыть edit (если есть)
            def s6():
                try:
                    edit_btn = driver.find_element(By.CSS_SELECTOR, "a.edit.button")
                    print("edit.button найден:", edit_btn.is_displayed())
                    if edit_btn.is_displayed():
                        safe_click(edit_btn, "edit.button", use_js=True)
                        wait_for_page_load()
                        time.sleep(1)
                        print("Перешли в режим редактирования (если система его открыла).")
                except NoSuchElementException:
                    print("edit.button не найден (это не всегда ошибка).")
            run_step("Проверка режима редактирования", s6)

            # STEP 7 — вкладка "СВЕДЕНИЯ"
            def s7():
                ok = open_tab_if_needed("СВЕДЕНИЯ")
                print("open_tab_if_needed('СВЕДЕНИЯ') =", ok)
                if not ok:
                    raise Exception("Не удалось открыть вкладку 'СВЕДЕНИЯ'")
            run_step("Открытие вкладки 'СВЕДЕНИЯ'", s7)

            # STEP 8 — сбор данных
            def s8():
                contract = get_contract_number()
                appeal_type = get_appeal_type()
                address = get_address()
                region = get_region()
                oblast = get_oblast()

                print("contract:", contract)
                print("appeal_type:", appeal_type)
                print("address:", address)
                print("region:", region)
                print("oblast:", oblast)

                return contract, appeal_type, address, region, oblast

            contract, appeal_type, address, region, oblast = run_step("Сбор данных из 'СВЕДЕНИЯ'", s8)

            # STEP 9 — если адрес пустой → PDF и ОБНОВИТЬ address
            def s9():
                nonlocal address
                if address:
                    print("Адрес уже есть, PDF не нужен.")
                    return address

                addr2 = extract_address_from_pdf()
                print("Адрес из PDF:", addr2)

                if addr2:
                    address = addr2
                return address

            run_step("Извлечение адреса из PDF (если нужно)", s9)

            # STEP 10 — определение региона
            def s10():
                cols = detect_region_columns(address, region, oblast, contract)
                print("address (final):", address)
                print("region_columns:", cols)
                return cols

            region_columns = run_step("Определение региона (колонки Excel)", s10)

            # STEP 11 — поиск исполнителя
            def s11():
                if not region_columns:
                    return None
                ex = find_executor(region_columns, appeal_type)
                print("executor_name:", ex)
                return ex

            executor_name = run_step("Поиск исполнителя в Excel", s11)

            if not executor_name:
                print("➡️ Исполнитель не найден — пропуск карточки.")
                skip_card("в Excel нет исполнителя для типа/региона")
                continue

            # STEP 12 — вкладка "ХОД ИСПОЛНЕНИЯ"
            def s12():
                ok = open_tab_if_needed("ХОД ИСПОЛНЕНИЯ")
                print("open_tab_if_needed('ХОД ИСПОЛНЕНИЯ') =", ok)
                if not ok:
                    raise Exception("Не удалось открыть вкладку 'ХОД ИСПОЛНЕНИЯ'")
            run_step("Открытие вкладки 'ХОД ИСПОЛНЕНИЯ'", s12)

            # STEP 13 — select + contains
            def s13():
                select_el = wait.until(
                    EC.presence_of_element_located(
                        (By.CSS_SELECTOR, "select[name^='of_69803[of_69804]']")
                    )
                )
                options_text = [o.text.strip() for o in Select(select_el).options if o.text.strip()]
                ex_norm = normalize_text(executor_name)
                exists = any(ex_norm in normalize_text(t) for t in options_text)
                print(f"Исполнитель '{executor_name}' есть в списке (contains):", exists)
                return select_el
            run_step("Поиск select и проверка исполнителя (contains)", s13)

            # STEP 14 — выбрать исполнителя
            def s14():
                select_el2 = wait.until(
                    EC.presence_of_element_located(
                        (By.CSS_SELECTOR, "select[name^='of_69803[of_69804]']")
                    )
                )

                ok = select_by_contains(select_el2, executor_name)
                if not ok:
                    sel = Select(select_el2)
                    sample = [o.text for o in sel.options[:30]]
                    raise Exception(f"Не нашли option contains: {executor_name}\nПримеры option: {sample}")

                sel = Select(select_el2)
                current = (sel.first_selected_option.text or "").strip()
                print("✅ Выбрано сейчас:", repr(current))

                if current and normalize_text(executor_name) not in normalize_text(current):
                    print("⚠️ Внимание: выбранный текст не содержит имя исполнителя, но выбор мог быть через JS-рендер.")

            run_step("Выбор исполнителя в select (без SAVE)", s14)

            # STEP 15 — SAVE
            def s15():
                if not DESTRUCTIVE_TEST:
                    print("DESTRUCTIVE_TEST=False: пропускаем Save/Далее.")
                    return
                save_btn = wait.until(EC.element_to_be_clickable((By.NAME, "save")))
                print("💾 Нажимаем SAVE...")
                safe_click(save_btn, "save", use_js=True)
                wait_for_page_load()
                time.sleep(1)
                wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "a.sb-js-occ-state-change-button")))
                print("✅ Кнопка 'Далее' появилась")
            run_step("SAVE + ожидание кнопки 'Далее'", s15)

            # STEP 16 — Далее
            def s16():
                if not DESTRUCTIVE_TEST:
                    print("DESTRUCTIVE_TEST=False: пропускаем 'Далее'.")
                    return
                next_btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "a.sb-js-occ-state-change-button")))
                print("➡️ Нажимаем 'Далее'...")
                safe_click(next_btn, "next", use_js=True)
                wait_for_page_load()
                time.sleep(1)
            run_step("Нажатие кнопки 'Далее'", s16)

            # STEP 17 — Вперёд
            def s17():
                ok = click_next_card()
                print("click_next_card() =", ok)
                if not ok:
                    raise Exception("Не удалось нажать 'Вперед'")
            run_step("Нажатие 'Вперед' (следующая заявка)", s17)

            print("\n✅ Карточка обработана. Переходим к следующей...\n")

        except KeyboardInterrupt:
            print("\n\n🛑 Тестовый цикл остановлен пользователем")
            break
        except Exception as e:
            print("❌ Ошибка в тестовом цикле:", e)
            logging.error(f"Ошибка в тестовом цикле: {e}\n{traceback.format_exc()}")
            driver.refresh()
            wait_for_page_load()
            time.sleep(3)
            continue

# ---------------- СТАРТ ----------------
if __name__ == "__main__":
    try:
        if TEST_MODE:
            test_pipeline_full()
        else:
            main_loop_hybrid()
    except KeyboardInterrupt:
        print("\n\n🛑 Завершено")
    finally:
        print("\n✅ Браузер остаётся открытым")
        input("Нажмите Enter для выхода...")
