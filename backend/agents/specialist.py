from ..common import require


class Specialist:
    async def accept(self, assignment, gateway):
        """Each participant interprets its own signed instruction before using its tool."""
        intent = await gateway.choose(assignment['instruction'])
        require(intent == self.skill, 'Specialist declined an incompatible instruction')
        return assignment['ledger']
