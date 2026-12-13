import org.fidetype.DecisionKind;
import org.fidetype.DecisionTracker;
import org.fidetype.NativeError;
import org.fidetype.StreamValidator;
import org.fidetype.ValidationException;

public class Consumer {
    public static void main(String[] args) {
        try (StreamValidator validator = new StreamValidator()) {
            try {
                validator.push("{");
                throw new AssertionError("Accepted an incomplete record");
            } catch (ValidationException expected) {
                if (expected.getError() != NativeError.INVALID) throw expected;
            }
        }
        try (DecisionTracker tracker = new DecisionTracker()) {
            var decision = tracker.push("{");
            if (decision.getKind() != DecisionKind.INVALID || decision.getErrors().isEmpty()) {
                throw new AssertionError("Expected native tracker diagnostics");
            }
        }
        System.out.println("Packaged validator and decision tracker passed.");
    }
}
