# MVP — пассивная View + тестируемый Presenter

## View (тонкий MonoBehaviour, без логики)

```csharp
public sealed class HudView : MonoBehaviour
{
    [SerializeField] private TMP_Text _scoreLabel;
    [SerializeField] private Button _pauseButton;

    public event Action PauseClicked;

    private void Awake()
    {
        _pauseButton.onClick.AddListener(() => PauseClicked?.Invoke());
    }

    public void SetScore(int score)
    {
        _scoreLabel.text = score.ToString();
    }

    public void SetPaused(bool paused)
    {
        gameObject.SetActive(!paused);
    }
}
```

## Presenter (plain C# — тестируется в EditMode)

```csharp
public sealed class HudPresenter : IDisposable
{
    private readonly GameState _state; // plain C# модель, не Unity-объект
    private readonly HudView _view;

    public HudPresenter(GameState state, HudView view)
    {
        _state = state;
        _view = view;
        _state.ScoreChanged += OnScoreChanged;
        _view.PauseClicked += OnPauseClicked;
        OnScoreChanged(_state.Score);
    }

    public void Dispose()
    {
        _state.ScoreChanged -= OnScoreChanged;
        _view.PauseClicked -= OnPauseClicked;
    }

    private void OnScoreChanged(int score)
    {
        _view.SetScore(score);
    }

    private void OnPauseClicked()
    {
        _state.TogglePause();
    }
}
```

## Composition root

```csharp
public sealed class GameBootstrap : MonoBehaviour
{
    [SerializeField] private HudView _hudView;

    private HudPresenter _presenter;

    private void Awake()
    {
        var state = new GameState();
        _presenter = new HudPresenter(state, _hudView);
    }

    private void OnDestroy()
    {
        _presenter?.Dispose();
    }
}
```

## Правила

- View: только отображение + проброс событий наружу. Никаких решений.
- Presenter: вся логика UI. Не наследует MonoBehaviour — чистый C#.
- Модель (`GameState`): доменные данные и правила, не знает о UI.
- Тесты: EditMode-тесты инстанцируют Presenter + mock View, без сцены.
