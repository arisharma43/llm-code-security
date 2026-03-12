void SetBackgroundColor(int par)
{
    if ( par == STROKING ) { send(" 0 0 0 0 K"); }
    else                   { send(" 0 0 0 0 k"); }
}