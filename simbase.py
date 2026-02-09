import re
import time
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC

URL = "https://simba.khc.kz"
CHECK_INTERVAL = 15
EXECUTOR_FILE = "executors.xlsx"

driver = webdriver.Chrome()
wait = WebDriverWait(driver, 20)


# ---------------- ЗАГРУЗКА EXCEL ----------------

def load_executor_rules():
    df = pd.read_excel(EXECUTOR_FILE)
    df.fillna("", inplace=True)
    return df

executor_rules = load_executor_rules()


def find_executor(address, appeal_type):
    address = (address or "").lower()
    appeal_type = (appeal_type or "").lower()

    for _, row in executor_rules.iterrows():
        region = str(row["Регион / Город"]).lower()
        appeal = str(row["Тип обращения"]).lower()

        if region in address and appeal in appeal_type:
            return row["Исполнитель"]
        if region in address and appeal == "":
            return row["Исполнитель"]
        if region == "" and appeal in appeal_type:
            return row["Исполнитель"]

    return None


# ---------------- НАВИГАЦИЯ ----------------

def open_tasks_page():
    driver.get(URL)
    wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button.ad_logo"))).click()
    wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "a.sb-indicator-link.ind"))).click()


def open_first_request():
    wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "td.js_list_dflt_col a")))
    driver.find_element(By.CSS_SELECTOR, "td.js_list_dflt_col a").click()


# ---------------- СБОР ДАННЫХ ----------------

def get_contract_prefix():
    blocks = driver.find_elements(By.CSS_SELECTOR, "div.field_view_value_container")
    for b in blocks:
        match = re.search(r"[А-ЯA-Z]+/\d+", b.text)
        if match:
            return match.group(0)
    return None


def get_appeal_type():
    try:
        return driver.find_element(By.CSS_SELECTOR, "span.obj_field_param").text
    except:
        return ""


def get_address():
    blocks = driver.find_elements(By.CSS_SELECTOR, "div.field_view_value_container")
    for b in blocks:
        if "обл" in b.text or "г." in b.text:
            return b.text
    return ""


# ---------------- ХОД ИСПОЛНЕНИЯ ----------------

def open_execution_block():
    wait.until(EC.element_to_be_clickable((By.ID, "field_el_of_69731"))).click()


def ensure_edit_mode():
    edit_buttons = driver.find_elements(By.CSS_SELECTOR, "a.edit.button")
    if edit_buttons:
        edit_buttons[0].click()
        time.sleep(1)


def choose_executor(address, appeal_type):
    executor_name = find_executor(address, appeal_type)

    if not executor_name:
        print("❌ Исполнитель не найден в Excel")
        return False

    print("👤 Назначаем:", executor_name)

    select_element = wait.until(EC.presence_of_element_located((By.NAME, "of_69803[of_69804][0]")))
    select = Select(select_element)

    try:
        select.select_by_visible_text(executor_name)
        return True
    except:
        print("⚠ Исполнитель не найден в списке системы")
        return False


def save_if_possible():
    try:
        driver.find_element(By.NAME, "save").click()
        print("💾 Сохранено")
    except:
        print("Сохранение не требуется")


def send_to_execution():
    wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "a.sb-js-occ-state-change-button"))).click()


def go_next():
    time.sleep(2)
    driver.find_element(By.CSS_SELECTOR, "a.a_nav_right").click()


# ---------------- ОБРАБОТКА ЗАЯВКИ ----------------

def process_one_request():
    wait.until(EC.presence_of_element_located((By.XPATH, "//div[text()='СВЕДЕНИЯ']")))

    contract = get_contract_prefix()
    appeal_type = get_appeal_type()
    address = get_address()

    print(f"\n📄 Обработка заявки | Договор: {contract} | Тип: {appeal_type} | Адрес: {address}")

    open_execution_block()
    ensure_edit_mode()

    success = choose_executor(address, appeal_type)

    if success:
        save_if_possible()
        send_to_execution()
        go_next()
    else:
        print("⏭ Пропуск заявки — нет подходящего исполнителя")
        go_next()


# ---------------- ГЛАВНЫЙ ЦИКЛ ----------------

def main_loop():
    open_tasks_page()
    open_first_request()

    while True:
        try:
            process_one_request()
        except Exception as e:
            print("Ошибка:", e)
            driver.refresh()
            time.sleep(5)

        if "Нет записей" in driver.page_source:
            print("📭 Новых заявок нет. Ждём...")
            time.sleep(CHECK_INTERVAL)
            driver.refresh()


# ---------------- СТАРТ ----------------

if __name__ == "__main__":
    main_loop()
