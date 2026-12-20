# Output profiles

Choose a profile by the operation the receiving app will perform. Text represents a hypothesis a person may want to type. Intent represents a discrete command. Control represents a quantity such as cursor velocity, with units and a coordinate frame.

**Example.** For an on-screen keyboard, moving the pointer needs the control profile. Selecting a key can be a discrete intent. Inserting a decoded phrase uses the text profile. A stream can carry more than one profile.

[Diagram: Intent events](../wiki/diagrams/index.html#s15)

## Related rules

[PRF-1](../spec/nts-1.0-rc5.md#71-profile-model) assigns each event one profile. [INT-S1](../spec/nts-1.0-rc5.md#73-intent-profile-development) forbids committing a null-role intent. [CTL-T6](../spec/nts-1.0-rc5.md#74-control-profile-development) requires zero velocity when the velocity command expires.

## Next steps

[Trace a control decision from decoder to bridge](../wiki/diagrams/index.html#s17). [All concept guides](concepts.md).
