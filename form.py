import streamlit as st
from db import get_product_by_article, update_product, add_product, delete_product, in_orders
from PIL import Image
import os, hashlib

UPLOAD_DIR = "import"
os.makedirs(UPLOAD_DIR, exist_ok=True)

def resize_image(path, size=(300,200)):
    Image.open(path).resize(size, Image.Resampling.LANCZOS).save(path)

def page_form():
    
    editing = st.session_state.get("edit_article") is not None
    st.title("Редактирование товара" if editing else "Новый товар")
    p = get_product_by_article(st.session_state.edit_article) if editing else None
    if editing and not p:
        st.error("Товар не найден")
        if st.button("Назад"): st.session_state.page = "products"; st.session_state.editing_open = False; st.rerun()
        return

    with st.form("product_form"):
        col1,col2 = st.columns(2)
        with col1:
            article = st.text_input("Артикул *", value=p["article"] if p else "", disabled=editing)
            name = st.text_input("Наименование *", value=p["name"] if p else "")
            category = st.text_input("Категория", value=p.get("category") if p else "")
            manufacturer = st.text_input("Производитель", value=p.get("manufacturer") if p else "")
            supplier = st.text_input("Поставщик", value=p.get("supplier") if p else "")
            default_unit = p["unit"] if p and p["unit"] in ["шт.", "кг", "л", "м", "уп.", "кор."] else "шт."
            unit = st.selectbox("Ед. измерения", ["шт.", "кг", "л", "м", "уп.", "кор."], index=["шт.", "кг", "л", "м", "уп.", "кор."].index(default_unit))
        with col2:
            price = st.number_input("Цена (₽) *", min_value=0.0, step=0.01, value=float(p["price"]) if p else 0.0)
            discount = st.slider("Скидка (%)", 0, 100, int(p.get("discount")) if p else 0)
            stock = st.number_input("На складе", min_value=0, step=1, value=int(p.get("stock_quantity")) if p else 0)
            description = st.text_area("Описание", value=p.get("description") if p else "", height=80)

        current_photo = p.get("photo_url") if p else None
        if current_photo and os.path.exists(current_photo):
            st.image(current_photo, width=150, caption="Текущее фото")
        uploaded_file = st.file_uploader("Загрузить новое изображение (300x200)", type=["png","jpg","jpeg"])

        c1,c2,c3 = st.columns(3)
        save = c1.form_submit_button("Сохранить", type="primary")
        cancel = c2.form_submit_button("Отмена")
        delete = c3.form_submit_button("Удалить", disabled=(not editing))

    if cancel: st.session_state.page = "products"; st.session_state.editing_open = False; st.rerun()
    if delete and editing and p:
        if in_orders(p["article"]): st.warning("Товар в заказах нельзя удалить")
        else:
            ok, photo_path = delete_product(p["article"])
            if ok:
                if photo_path and os.path.exists(photo_path) and photo_path != "import/picture.png": os.remove(photo_path)
                st.success("Товар удалён"); st.session_state.page = "products"; st.session_state.editing_open = False; st.rerun()
            else: st.error(photo_path)

    if save:
        if not article or not name: st.error("Артикул и наименование обязательны")
        elif price < 0 or stock < 0: st.error("Цена и количество не могут быть отрицательными")
        else:
            photo_url = current_photo
            if uploaded_file:
                ext = uploaded_file.name.split('.')[-1]
                new_path = os.path.join(UPLOAD_DIR, f"{article if editing else 'new'}_{hashlib.md5(uploaded_file.getvalue()).hexdigest()[:8]}.{ext}")
                with open(new_path, "wb") as f: f.write(uploaded_file.getbuffer())
                resize_image(new_path); photo_url = new_path
                if current_photo and os.path.exists(current_photo) and current_photo != "import/picture.png": os.remove(current_photo)

            data = {"article":article,"name":name,"unit":unit,"price":price,"supplier":supplier,"manufacturer":manufacturer,"category":category,"discount":discount,"stock_quantity":stock,"description":description}
            if editing:
                old = update_product(p["article"], data, photo_url or "")
                if old and old != photo_url and os.path.exists(old) and old != "import/picture.png": os.remove(old)
                st.success("Товар обновлён")
            else:
                ok,msg = add_product(data, photo_url or "")
                if not ok: st.error(msg); return
                st.success("Товар добавлен")
            st.session_state.page = "products"; st.session_state.editing_open = False; st.rerun()

    if st.button("Назад к списку"): st.session_state.page = "products"; st.session_state.editing_open = False; st.rerun()