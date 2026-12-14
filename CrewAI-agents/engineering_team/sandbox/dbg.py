import backend, time
provider = {"AAPL": 190.0}
def p(sym): return provider[sym.upper()]
mgr = backend.AccountManager(price_provider=p)
a = mgr.create_account("w")
a.deposit(1_000)
t = a.buy("AAPL", 5)
print("buy txn:", t)
print("cash after buy:", a.cash_balance())
for tx in a.transactions():
    print(tx)