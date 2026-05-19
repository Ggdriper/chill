import sqlite3
import pandas as pd
import re

DB = "bicycle"

def main():
    conn = sqlite3.connect(DB)
    
    conn.executescript('''
        DROP TABLE IF EXISTS order_items;
        DROP TABLE IF EXISTS orders;
        DROP TABLE IF EXISTS products;
        DROP TABLE IF EXISTS pickup_points;
        DROP TABLE IF EXISTS users;
    ''')
    
    conn.executescript('''
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            login TEXT UNIQUE, password TEXT,
            role TEXT CHECK(role IN ('Клиент','Менеджер','Администратор')),
            full_name TEXT
        );
        CREATE TABLE pickup_points (id INTEGER PRIMARY KEY AUTOINCREMENT, address TEXT);
        CREATE TABLE products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            article TEXT UNIQUE, name TEXT, unit TEXT, price REAL,
            supplier TEXT, manufacturer TEXT, category TEXT,
            discount INTEGER, stock_quantity INTEGER, description TEXT, photo_url TEXT
        );
        CREATE TABLE orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_number INTEGER UNIQUE, user_id INTEGER, order_date TEXT,
            delivery_date TEXT, pickup_point_id INTEGER, status TEXT,
            total REAL,
            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(pickup_point_id) REFERENCES pickup_points(id)
        );
        CREATE TABLE order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER, product_id INTEGER, quantity INTEGER, price_at_time REAL,
            FOREIGN KEY(order_id) REFERENCES orders(id) ON DELETE CASCADE,
            FOREIGN KEY(product_id) REFERENCES products(id)
        );
    ''')
    
    # Импорт пользователей
    df_user = pd.read_excel("import/user_import.xlsx", names=['role','full_name','login','password'])
    df_user['role'] = df_user['role'].replace({'Авторизированный клиент':'Клиент'})
    df_user.to_sql('users', conn, if_exists='append', index=False)
    
    # Импорт пунктов выдачи
    df_point = pd.read_excel("import/Пункты выдачи_import.xlsx", header=None, names=['address'])
    df_point.to_sql('pickup_points', conn, if_exists='append', index=False)
    
    # Импорт товаров
    df_prod = pd.read_excel("import/Tovar.xlsx", names=[
        'article','name','unit','price','supplier','manufacturer','category',
        'discount','stock_quantity','description','photo'
    ])
    df_prod['photo_url'] = df_prod['photo'].apply(lambda x: f"import/{x}" if pd.notna(x) else None)
    df_prod.drop(columns=['photo'], inplace=True)
    df_prod.to_sql('products', conn, if_exists='append', index=False)
    
    # Импорт заказов
    df_order = pd.read_excel("import/Заказ_import.xlsx", names=[
        'order_number','articles','order_date','delivery_date','point_idx','customer','code','status'
    ])
    # Статусы
    df_order['status'] = df_order['status'].replace({'Новый':'новый', 'Завершен':'доставлен'})
    df_order['order_date'] = pd.to_datetime(df_order['order_date'], errors='coerce', dayfirst=True).dt.date
    df_order['delivery_date'] = pd.to_datetime(df_order['delivery_date'], errors='coerce', dayfirst=True).dt.date
    df_order['order_date'] = df_order['order_date'].where(pd.notna(df_order['order_date']), None)
    df_order['delivery_date'] = df_order['delivery_date'].where(pd.notna(df_order['delivery_date']), None)
    
    # Словари для связей
    users = {r['full_name']: r['id'] for _, r in pd.read_sql("SELECT id, full_name FROM users", conn).iterrows()}
    points = {i+1: pid for i, pid in enumerate(pd.read_sql("SELECT id FROM pickup_points", conn)['id'])}
    prods = {r['article']: (r['id'], r['price']) for _, r in pd.read_sql("SELECT id, article, price FROM products", conn).iterrows()}
    
    for _, row in df_order.iterrows():
        # Парсинг артикулов и количеств (поддержка русских букв)
        items = re.findall(r'([A-ZА-Я0-9]+),\s*(\d+)', row['articles'])
        if not items:
            continue
        total = 0
        order_items = []
        for art, qty in items:
            art = art.strip()
            if art not in prods:
                continue
            pid, price = prods[art]
            total += price * int(qty)
            order_items.append((pid, int(qty), price))
        
        user_id = users.get(row['customer'])
        point_id = points.get(row['point_idx']) if row['point_idx'] in points else None
        
        cur = conn.cursor()
        cur.execute('''
            INSERT INTO orders (order_number, user_id, order_date, delivery_date, pickup_point_id, status, total)
            VALUES (?,?,?,?,?,?,?)
        ''', (row['order_number'], user_id, row['order_date'], row['delivery_date'], point_id, row['status'], total))
        order_db_id = cur.lastrowid
        
        for pid, qty, price in order_items:
            cur.execute('INSERT INTO order_items (order_id, product_id, quantity, price_at_time) VALUES (?,?,?,?)',
                        (order_db_id, pid, qty, price))
        conn.commit()
    
    conn.close()
    print("создана")

if __name__ == "__main__":
    main()