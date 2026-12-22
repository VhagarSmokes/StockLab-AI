# StockLab AI

[Open the inventory simulator](https://stocklab-mg-2a7e6.fluffypaver5.chatgpt.site)

How many units should a store reorder when a missed sale costs more than holding extra stock? In **Policy replay**, raise the shortage cost and compare the two order histories. The difference is easiest to see on days when demand jumps.

![Inventory policy replay](https://stocklab-mg-2a7e6.fluffypaver5.chatgpt.site/walkthrough.png)

The sample covers 2,160 simulated store-days across 12 stores. On the held-out data the demand model missed by 6.67 units on average, compared with 10.73 for the baseline. These numbers describe the simulation only.

The Python app also keeps a product ledger. Preview movements before committing them, then ask about a saved SKU or search an indexed document.
