using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using Fidetype;

class Conformance
{
    static void Require(bool condition, string check)
    {
        if (!condition) throw new Exception(check);
    }

    static List<StreamEvent> Read(string path)
    {
        var events = new List<StreamEvent>();
        using (var validator = new StreamValidator())
            foreach (string line in File.ReadLines(path, Encoding.UTF8))
                events.Add(validator.Push(line));
        return events;
    }

    static void Reject(string path)
    {
        try { Read(path); }
        catch (ValidatorException e)
        {
            Require(e.Status == NativeStatus.Invalid && !String.IsNullOrEmpty(e.Message), "native error");
            return;
        }
        throw new Exception("Expected rejection: " + Path.GetFileName(path));
    }

    static string TextDecision(int seq, int utterance, bool final, string action, string shown)
    {
        return "{\"type\":\"trust_decision\",\"seq\":" + seq + ",\"utterance\":" + utterance +
            ",\"is_final\":" + (final ? "true" : "false") + ",\"action\":\"" + action +
            "\",\"p_top1\":0.9,\"score_semantics\":\"calibrated_prob\",\"shown\":" + shown + "}";
    }

    static void CheckDecisions(string vectors)
    {
        var tracker = new DecisionTracker();
        TrackedDecision offer;
        var document = new List<string>();
        using (tracker)
        {
            var preview = tracker.Push(TextDecision(0, 0, false, "COMMIT", "[\"preview\"]"));
            Require(preview.Kind == DecisionKind.Preview && preview.ForwardableText == null, "preview");
            offer = tracker.Push(TextDecision(1, 0, true, "OFFER", "[\"first\",\"second\"]"));
            Require(offer.Kind == DecisionKind.Offer && offer.ForwardableText == null, "offer");
            string final = TextDecision(2, 1, true, "COMMIT", "[\"A\\ud83c\\udf1f\"]");
            var commit = tracker.Push(final);
            Require(commit.Kind == DecisionKind.Commit && commit.Profile == "text", "final text");
            document.Add(commit.ForwardableText);
            var duplicate = tracker.Push(final);
            Require(duplicate.Kind == DecisionKind.Invalid && duplicate.Errors.Length > 0 &&
                    duplicate.ForwardableText == null, "duplicate final");
            var abstain = tracker.Push(TextDecision(3, 2, true, "ABSTAIN", "[]"));
            Require(abstain.Kind == DecisionKind.Abstain && abstain.ForwardableText == null, "abstain");
            string prefix = TextDecision(4, 3, true, "COMMIT", "[\"one\"]").TrimEnd('}') +
                ",\"complete\":false,\"n_words_committed\":1,\"n_words_top1\":2}";
            Require(tracker.Push(prefix).ForwardableText == "one", "only the committed prefix");
            var blank = tracker.Push(TextDecision(5, 4, true, "COMMIT", "[\" \"]"));
            Require(blank.ForwardableText == null && blank.Warnings.Length > 0, "blank commit warning");
            var unknowns = File.ReadAllLines(Path.Combine(vectors, "fep-0001", "f58-td-v11-unknown-enums.jsonl"));
            for (int i = 0; i < 2; i++)
            {
                var unknown = tracker.Push(unknowns[i]);
                Require(unknown.Kind == DecisionKind.Unknown && unknown.ForwardableText == null, "unknown");
            }
            Require(tracker.Push(unknowns[2]).ForwardableText == "cd", "known minor-version commit");
            var malformed = tracker.Push("{");
            Require(malformed.Kind == DecisionKind.Invalid && malformed.Errors.Length > 0, "parse failure");
        }
        Require(document.Count == 1 && document[0] == "A\U0001F31F", "copied Unicode text");
        Require(String.Join("|", offer.Offered) == "first|second", "retained choices after disposal");
        tracker.Dispose();
        try { tracker.Push("{}"); throw new Exception("disposed tracker accepted a push"); }
        catch (ObjectDisposedException) { }
        using (var intents = new DecisionTracker())
        {
            string[] lines = File.ReadAllLines(Path.Combine(vectors, "kit", "fep-0003", "k21-intent-decision-log.jsonl"));
            var intent = intents.Push(lines[0]);
            Require(intent.Kind == DecisionKind.Commit && intent.Profile == "intent" && intent.ForwardableText == null,
                    "intent commit cannot supply document text");
        }
    }

    static void Main(string[] args)
    {
        string vectors = args[0];
        CheckDecisions(vectors);
        var dense = Read(Path.Combine(vectors, "fep-0001", "f01-segments.jsonl"));
        Require(dense.Count == 8 && dense[0].Kind == StreamEventKind.Header && dense[0].VocabularySize == 28,
                "header layout");
        Require(dense[1].Kind == StreamEventKind.Frame && dense[2].Time == 0.04, "frame layout");
        Require(dense[3].Kind == StreamEventKind.SegmentEnd && dense[7].Kind == StreamEventKind.End, "boundaries");
        Require(dense[1].LogProbabilities.Length == 28 &&
                Math.Abs(dense[1].LogProbabilities[0] + 3.400363) < 1e-6, "retained dense row after disposal");
        Require(dense[0].LogProbabilities == null, "no row on header");
        var sparse = Read(Path.Combine(vectors, "v0.1", "v42-sparse-valid.jsonl"));
        var row = sparse[1].LogProbabilities;
        Require(row.Length == 28 && Math.Abs(Math.Exp(row[0]) - 0.6) < 1e-6 &&
                Math.Abs(Math.Exp(row[2]) * 26 - 0.1) < 1e-6, "expanded sparse row");
        var hypothesis = Read(Path.Combine(vectors, "fep-0001", "f08-evidence-code-points.jsonl"));
        Require(hypothesis[1].Kind == StreamEventKind.Hypothesis && hypothesis[1].IsFinal, "Unicode hypothesis");
        Reject(Path.Combine(vectors, "v0.1", "v43-sparse-unnormalised.jsonl"));
        Reject(Path.Combine(vectors, "fep-0001", "f09-evidence-length.jsonl"));

        var validator = new StreamValidator();
        try
        {
            foreach (string bad in new[] { "{}", "{}\0{}", "\uD800" })
            {
                try { validator.Push(bad); }
                catch (ValidatorException e)
                {
                    Require(bad == "{}" && e.Status == NativeStatus.Invalid, "invalid JSON event");
                    continue;
                }
                catch (ArgumentException)
                {
                    Require(bad != "{}", "encoding errors must precede the native call");
                    continue;
                }
                throw new Exception("invalid input accepted");
            }
        }
        finally { validator.Dispose(); }
        validator.Dispose();
        try { validator.Push("{}"); }
        catch (ObjectDisposedException)
        {
            Console.WriteLine("Decision tracker and stream validator conformance and lifetime checks passed.");
            return;
        }
        throw new Exception("disposed handle accepted a push");
    }
}
