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

    static void Main(string[] args)
    {
        string vectors = args[0];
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
            Console.WriteLine("Stream validator conformance and lifetime checks passed.");
            return;
        }
        throw new Exception("disposed handle accepted a push");
    }
}
