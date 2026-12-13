using System;
using System.IO;
using System.Runtime.InteropServices;
using Fidetype;

class Program
{
    static int Main(string[] args)
    {
        if (args.Length != 1 || !Path.IsPathFullyQualified(args[0])) return 2;
        IntPtr handle;
        try { handle = NativeLibrary.Load(args[0]); }
        catch (DllNotFoundException) { return 3; }
        catch (BadImageFormatException) { return 3; }
        NativeLibrary.SetDllImportResolver(typeof(StreamValidator).Assembly,
            (name, assembly, searchPath) => name == "fidetype_c" ? handle : IntPtr.Zero);
        return ExerciseBindings();
    }

    static int ExerciseBindings()
    {
        using (var validator = new StreamValidator())
        {
            var header = validator.Push("{\"type\":\"header\",\"spec_version\":\"0.1\"," +
                "\"vocab\":[\"<blank>\",\"a\"],\"vocab_type\":\"char\",\"blank_id\":0}");
            if (header.Kind != StreamEventKind.Header || header.VocabularySize != 2) return 1;
        }
        using (var tracker = new DecisionTracker())
        {
            var offer = tracker.Push("{\"type\":\"trust_decision\",\"seq\":0,\"utterance\":0," +
                "\"is_final\":true,\"action\":\"OFFER\",\"shown\":[\"a\"],\"p_top1\":0.9," +
                "\"score_semantics\":\"calibrated_prob\"}");
            if (offer.Kind != DecisionKind.Offer || offer.ForwardableText != null) return 1;
        }
        Console.WriteLine("Managed consumer validated a header and handled an offer.");
        return 0;
    }
}
