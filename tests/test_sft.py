"""The lessons for training, checked without torch."""
import json, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "train"))
import sft


class Tiny:                                               # a tokenizer of single characters
    def get_vocab(self): return {}
    def convert_tokens_to_ids(self, t): return 7
    def __call__(self, text, add_special_tokens=False): return {"input_ids": [ord(c) + 10 for c in text]}


class Lessons(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.plain, cls.clock = sft.lessons(40, 5, 0.0), sft.lessons(40, 5, 1.0)

    def test_only_solved_jobs_teach(self):
        for t in self.plain + self.clock: self.assertTrue(t[-1][1].endswith("JOB DONE")); self.assertFalse(any("FAILED" in x for r, x in t[1:] if r == "user"))

    def test_nothing_is_known_before_it_was_seen(self):   # a part is picked only after the answer that showed its weight
        for t in self.plain:
            seen = set()
            for role, x in t:
                if role == "user": seen |= {w.split(":")[0] for w in x.split("Inspection of ")[1:]}
                elif not x.endswith("JOB DONE"):
                    for a in map(json.loads, x.split("\n")):
                        if a["type"] == "pick": self.assertIn(a["object"], seen)

    def test_the_clock_is_only_where_it_should_be(self):
        self.assertFalse(any("The work is finished by" in t[0][1] for t in self.plain)); self.assertTrue(all("The work is finished by" in t[0][1] for t in self.clock))

    def test_only_the_own_words_are_learned(self):
        c = sft.Chat(Tiny()); ids, lab = c.example(self.plain[0]); self.assertEqual(len(ids), len(lab)); own = "".join(chr(v - 10) for v in lab if v not in (-100, 7))
        self.assertEqual(own, "".join(x for r, x in self.plain[0] if r == "assistant"))

    def test_training_and_playing_see_the_same_text(self):
        c = sft.Chat(Tiny()); t = self.plain[0]; k = next(i for i, (r, _) in enumerate(t) if r == "assistant"); ids, _ = c.example(t); op = [ord(ch) + 10 for ch in c.opening(t[:k])]
        # <|im_end|> is one token in training and ten characters here
        text = lambda v: "".join("<|im_end|>" if x == 7 else chr(x - 10) for x in v); self.assertTrue(text(ids).startswith(text(op)))

    def test_answers_are_read_back(self):
        for r, x in self.plain[0]:
            if r == "assistant": s = sft.read(x); self.assertTrue(s is None if x.endswith("JOB DONE") else sft.write([{k: v for k, v in q.model_dump().items() if v is not None} for q in s]).count("\n") == x.count("\n"))
        with self.assertRaises(Exception): sft.read("I would first wait.")


if __name__ == "__main__": unittest.main()
