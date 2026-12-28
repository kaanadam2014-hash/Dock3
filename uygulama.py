"""Pnr Deck: bilgisayar penceresi."""
import tkinter as tk
from tkinter import messagebox
import qrcode

pencere = tk.Tk(); pencere.title("Pnr Deck"); pencere.configure(bg="#24272b", padx=24, pady=20); pencere.resizable(False, False)
def yazi(m, boy=12): tk.Label(pencere, text=m, bg="#24272b", fg="#e8e6e1", font=("Helvetica", boy), wraplength=320).pack(pady=4)
try:
    import sunucu
    adres, kod = sunucu.baslat()
except (Exception, SystemExit) as h:
    pencere.withdraw(); messagebox.showerror("Pnr Deck açılamadı", str(h)); raise SystemExit(1)
q = qrcode.QRCode(border=2); q.add_data(f"{adres}/#{kod}"); q.make()
m = q.get_matrix(); b = max(4, 260 // len(m))
c = tk.Canvas(pencere, width=b*len(m), height=b*len(m), bg="white", highlightthickness=0)
yazi("Telefonun kamerasıyla okut", 16); c.pack(pady=8)
for y, satir in enumerate(m):
    for x, dolu in enumerate(satir):
        if dolu: c.create_rectangle(x*b, y*b, (x+1)*b, (y+1)*b, fill="black", width=0)
yazi(f"{adres}   Kod: {kod}")
yazi("Telefon ve bilgisayar aynı Wi-Fi'de olmalı. Bu pencere açık kaldıkça deck çalışır.", 10)
pencere.mainloop()
