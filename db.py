import sqlite3
from datetime import datetime

DB_PATH = "bicycle"

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def auth_user(login, password):
    with get_conn() as conn:
        return conn.execute("SELECT id, role, full_name FROM users WHERE login=? AND password=?", (login, password)).fetchone()

def get_products(search="", supplier="", sort_by="", sort_order="", discount_range=""):
    with get_conn() as conn:
        sql = "SELECT * FROM products WHERE 1=1"
        p = []
        if supplier and supplier != "Все поставщики":
            sql += " AND supplier = ?"; p.append(supplier)
        if discount_range == "0-12.99": sql += " AND discount BETWEEN 0 AND 12.99"
        elif discount_range == "13-19": sql += " AND discount BETWEEN 13 AND 19"
        elif discount_range == "19+": sql += " AND discount > 19"
        rows = [dict(r) for r in conn.execute(sql, p).fetchall()]
        if search:
            sl = search.lower()
            rows = [r for r in rows if any(sl in str(r.get(k, "")).lower() for k in ('name','article','description','category','manufacturer','supplier'))]
        if sort_by == "price":
            rows.sort(key=lambda x: x.get("price",0), reverse=(sort_order=="desc"))
        elif sort_by == "stock":
            rows.sort(key=lambda x: x.get("stock_quantity",0), reverse=(sort_order=="desc"))
        else:
            rows.sort(key=lambda x: x.get("name",""))
        return rows

def get_product_by_article(article):
    with get_conn() as conn:
        r = conn.execute("SELECT * FROM products WHERE article=?", (article,)).fetchone()
        return dict(r) if r else None

def get_product_by_id(pid):
    with get_conn() as conn:
        r = conn.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
        return dict(r) if r else None

def get_suppliers():
    with get_conn() as conn:
        return [r[0] for r in conn.execute("SELECT DISTINCT supplier FROM products WHERE supplier IS NOT NULL")]

def add_product(data, photo_path):
    try:
        with get_conn() as conn:
            conn.execute("INSERT INTO products (article,name,unit,price,supplier,manufacturer,category,discount,stock_quantity,description,photo_url) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                         (data["article"],data["name"],data["unit"],data["price"],data["supplier"],data["manufacturer"],data["category"],data["discount"],data["stock_quantity"],data["description"],photo_path))
            conn.commit()
            return True, ""
    except sqlite3.IntegrityError:
        return False, "Товар с таким артикулом уже существует"

def update_product(article, data, photo_path):
    with get_conn() as conn:
        old = conn.execute("SELECT photo_url FROM products WHERE article=?", (article,)).fetchone()
        conn.execute("UPDATE products SET name=?,unit=?,price=?,supplier=?,manufacturer=?,category=?,discount=?,stock_quantity=?,description=?,photo_url=? WHERE article=?",
                     (data["name"],data["unit"],data["price"],data["supplier"],data["manufacturer"],data["category"],data["discount"],data["stock_quantity"],data["description"],photo_path,article))
        conn.commit()
        return old["photo_url"] if old else None

def delete_product(article):
    with get_conn() as conn:
        prod = conn.execute("SELECT id,photo_url FROM products WHERE article=?", (article,)).fetchone()
        if not prod: return False, "Товар не найден"
        if conn.execute("SELECT 1 FROM order_items WHERE product_id=? LIMIT 1", (prod["id"],)).fetchone():
            return False, "Товар есть в заказах удаление запрещено"
        conn.execute("DELETE FROM products WHERE article=?", (article,))
        conn.commit()
        return True, prod["photo_url"]

def in_orders(article):
    with get_conn() as conn:
        prod = conn.execute("SELECT id FROM products WHERE article=?", (article,)).fetchone()
        return prod and conn.execute("SELECT 1 FROM order_items WHERE product_id=? LIMIT 1", (prod["id"],)).fetchone() is not None

def get_orders(user_id=None, role="guest"):
    with get_conn() as conn:
        if role in ("Администратор","Менеджер"):
            return [dict(r) for r in conn.execute("SELECT o.*, u.full_name as user_name FROM orders o JOIN users u ON o.user_id = u.id ORDER BY o.order_date DESC").fetchall()]
        return [dict(r) for r in conn.execute("SELECT * FROM orders WHERE user_id = ? ORDER BY order_date DESC", (user_id,)).fetchall()]

def get_order_items(order_id):
    with get_conn() as conn:
        return [dict(r) for r in conn.execute("SELECT oi.*, p.name, p.article, p.unit FROM order_items oi JOIN products p ON oi.product_id = p.id WHERE oi.order_id = ?", (order_id,)).fetchall()]

def add_order(user_id, items, total):
    with get_conn() as conn:
        try:
            cur = conn.execute("INSERT INTO orders (user_id, order_date, status, total) VALUES (?,?,?,?)", (user_id, datetime.now().isoformat(), "новый", total))
            oid = cur.lastrowid
            for pid,qty,price in items:
                conn.execute("INSERT INTO order_items (order_id, product_id, quantity, price_at_time) VALUES (?,?,?,?)", (oid,pid,qty,price))
            conn.commit()
            return True, oid
        except Exception as e:
            return False, str(e)

def update_order_status(order_id, new_status):
    with get_conn() as conn:
        conn.execute("UPDATE orders SET status=? WHERE id=?", (new_status, order_id))
        conn.commit()

def delete_order(order_id):
    with get_conn() as conn:
        status = conn.execute("SELECT status FROM orders WHERE id=?", (order_id,)).fetchone()
        if status and status["status"] != "новый":
            return False, "Можно удалять только заказы в статусе новый"
        conn.execute("DELETE FROM order_items WHERE order_id=?", (order_id,))
        conn.execute("DELETE FROM orders WHERE id=?", (order_id,))
        conn.commit()
        return True, ""
    
