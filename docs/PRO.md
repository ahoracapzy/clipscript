# Selling Clipscript Pro (for the project owner)

Everything runs on your own PC and your own update server. Nothing here needs a company, a bank gateway or a monthly service.

## 1. Put your wallet addresses on the payment page

1. Copy `tools/pay.example.json` to `~/.clipscript-keys/pay.json` and edit it: price, your wallet addresses (USDT on TRC20 and/or BEP20), how buyers contact you.
2. Run `python tools/pay.py publish`. It checks the addresses for typos, signs the file with your private key and uploads `pay.json` + `pay.json.sig` to the update server (same place as updates).
3. Users see the new price and addresses the next time they open **Settings > Pro**. To change an address later, edit the file and run the same command. An address that is not signed with your key is ignored by the app.

Send a tiny test amount to each address first. Only you hold the private key, so only you can change what the app shows.

## 2. When someone pays

1. Check the transaction in your wallet or a block explorer (right amount, right network).
2. Run `python tools/make-license.py --holder "buyer@example.com"` (add `--days 365` for a one-year key). It prints a key that starts with `CS1.` and writes a line to `~/.clipscript-keys/licenses.csv`.
3. Send the key to the buyer. They paste it in **Settings > Pro > Activate**. It works offline.

## 3. Cancel a key (refund, leaked key)

Add the key's id (printed by `make-license.py`, also in `licenses.csv`) to `"revoked": []` in your `pay.json` and run `python tools/pay.py publish`. Apps lock that key the next time they read the payment page.

## Honest limits

* Clipscript is open source (MIT). Someone technical can remove the check from their own copy. The key is for everyone else and for the official app. If bypassing becomes a real problem, the Pro code can move into a signed pack that only licensed users download.
* One key is not tied to one PC; a leaked key can be revoked as above.
* Buyers in some countries cannot use card gateways; crypto is the practical route. Check the tax and legal rules of your own country for selling software and receiving crypto.
