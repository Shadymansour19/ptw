

class Statistics:
    def __init__(self, title: str):
        self.title: str = title
        self.itemCount: dict[str, int] = {}

    def getItemsLabels(self) -> list[str]:
        return list(self.itemCount.keys())

    def addItem(self, itemLabel: str, count: int):
        self.itemCount[itemLabel] = self.itemCount.get(itemLabel, 0) + count

    def setItemCount(self, itemLabel: str, count: int):
        self.itemCount[itemLabel] = count
    
    def getItemCount(self, itemLabel: str) -> int:
        return self.itemCount.get(itemLabel, -1)
    
    def getSum(self) -> int:
        return sum(self.itemCount.values())

    