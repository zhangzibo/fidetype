using System;
using System.IO;
using System.Text;
using Fidetype;

class Validate
{
    static int Main(string[] args)
    {
        if (args.Length != 1)
        {
            Console.Error.WriteLine("Usage: Validate <stream.jsonl>");
            return 2;
        }
        int lineNumber = 0, records = 0, frames = 0;
        try
        {
            using (var validator = new StreamValidator())
            using (var reader = new StreamReader(args[0], new UTF8Encoding(true, true), false))
            {
                string line;
                while ((line = reader.ReadLine()) != null)
                {
                    lineNumber++;
                    if (String.IsNullOrWhiteSpace(line)) continue;
                    StreamEvent item;
                    try { item = validator.Push(line); }
                    catch (ArgumentException e)
                    {
                        Console.Error.WriteLine("Line {0}: {1}", lineNumber, e.Message);
                        return 1;
                    }
                    records++;
                    if (item.Kind == StreamEventKind.Frame) frames++;
                }
            }
            if (records == 0)
            {
                Console.Error.WriteLine("The file contains no records.");
                return 1;
            }
            Console.WriteLine("Validated {0} records, including {1} frames.", records, frames);
            return 0;
        }
        catch (ValidatorException e)
        {
            Console.Error.WriteLine("Line {0}: {1} ({2})", lineNumber, e.Message, e.Status);
            return 1;
        }
        catch (DecoderFallbackException)
        {
            Console.Error.WriteLine("Input is not valid UTF-8.");
            return 1;
        }
        catch (Exception e)
        {
            if (!(e is IOException || e is UnauthorizedAccessException || e is ArgumentException ||
                  e is DllNotFoundException || e is BadImageFormatException || e is EntryPointNotFoundException))
                throw;
            Console.Error.WriteLine(e.Message);
            return 2;
        }
    }
}
